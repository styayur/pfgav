# SPDX-License-Identifier: AGPL-3.0-only
import json
from pathlib import Path

import jsonschema
import pytest

from pfgav import cli, core, github, portfolio
from test_pfgav_core import transport

ROOT = Path(__file__).resolve().parents[1]


def schema(name, data):
    spec = core.read_json(ROOT / "pfgav/schemas" / (name + ".schema.json"))
    jsonschema.Draft202012Validator.check_schema(spec)
    jsonschema.validate(data, spec)


def plan():
    return portfolio.migrate(dict(owner="Ada", repositories={"repo1": 1}, budget=6))


def test_multi_owner_and_schema_roundtrip(tmp_path, capsys):
    cfg = plan()
    cfg["portfolios"].append(dict(name="tools", policy={"max_gets": 3},
        projects=[dict(target="other/repo2", repository_id=2, profile="experiment")]))
    def read(path, tag):
        if tag:
            return github.UNCHANGED, tag
        data, etag = transport(path, tag)
        if "other" in path and "branches" not in path:
            data.update(owner={"login": "other", "id": 5}, name="repo2", id=2)
        return data, etag
    cache = tmp_path / "cold.json"
    result = portfolio.batch(cfg, transport=read)
    schema("plan", cfg)
    schema("batch", result)
    assert result["requests"] == 4 and result["status"] == "PASS"
    schema("snapshot", result["results"][0]["snapshot"])
    cache.write_text(json.dumps(result))
    warm = portfolio.batch(cfg, cache=cache, transport=read)
    assert [r["snapshot"]["reused"] for r in warm["results"]] == [1, 1]
    assert all(r["changed"] is False for r in portfolio.compare(result, warm)["changes"])
    config = tmp_path / "plan.json"
    config.write_text(json.dumps(cfg))
    assert cli.main(["verify", str(cache), "--plan", str(config)]) == 0
    assert cli.main(["export", str(cache), "--output", str(tmp_path / "out.json")]) == 0
    assert cli.main(["compare", str(cache), str(tmp_path / "out.json")]) == 0
    cfg["portfolios"][1]["projects"][0]["profile"] = "documentation"
    with pytest.raises(ValueError):
        portfolio.verify(result, cfg)
    changed = portfolio.batch(cfg, cache=cache, transport=read)
    assert not any(r["snapshot"]["conditional"] for r in changed["results"])
    assert all(r["changed"] is None for r in portfolio.compare(result, changed)["changes"])


def test_inherited_policy_is_monotone():
    cfg = plan()
    cfg["policy"] = dict(require_protection=True, max_gets=3)
    group = cfg["portfolios"][0]
    with pytest.raises(ValueError):
        portfolio.resolve(cfg)
    project = group["projects"][0]
    project["profile"] = "software"
    project["contract"] = core.read_json(ROOT / "docs/foundation/pfgav.json")
    schema("contract", project["contract"])
    schema("plan", cfg)
    assert portfolio.resolve(cfg)[0]["limit"] == 3
    for override in (dict(require_protection=False), dict(max_gets=4), dict(max_gets=True), dict(write=True)):
        group["policy"] = override
        with pytest.raises(ValueError):
            portfolio.batch(cfg, transport=lambda *_: pytest.fail("must validate first"))
    group["policy"] = {}
    group["projects"].append(dict(project))
    with pytest.raises(ValueError):
        portfolio.resolve(cfg)


@pytest.mark.parametrize("reason", ["rate_limit", "network", "restricted"])
def test_batch_outages_and_recomputed_tampering(reason, monkeypatch):
    monkeypatch.setattr(github.time, "sleep", lambda _: None)
    cfg = portfolio.migrate(dict(owner="Ada", repositories={f"repo{i}": i for i in range(1, 6)}, budget=20))
    def fail(*args):
        raise github.Unavailable(reason)
    data = portfolio.batch(cfg, transport=fail)
    portfolio.verify(data, cfg)
    assert data["requests"] == {"network": 6, "rate_limit": 1, "restricted": 5}[reason]
    data.update(stopped="budget")
    data.pop("digest")
    with pytest.raises(ValueError):
        portfolio.verify(portfolio._seal(data), cfg)


def test_quota_cutoff_and_impossible_cost():
    cfg = plan()
    cfg["max_gets"] = 1
    partial = portfolio.batch(cfg, transport=transport)
    assert portfolio.verify(partial)["status"] == "PARTIAL"
    cfg = plan()
    result = portfolio.batch(cfg, transport=transport)
    snapshot = result["results"][0]["snapshot"]
    result["requests"] = snapshot["requests"] = 1
    for obj in (snapshot, result):
        obj.pop("digest")
        obj["digest"] = core.digest(obj)
    with pytest.raises(ValueError):
        portfolio.verify(result, cfg)

def test_budget_during_retry_and_outage_cutoff(monkeypatch):
    monkeypatch.setattr(github.time, "sleep", lambda _: None)
    cfg = plan()
    cfg["max_gets"] = 2

    def fail_branch(path, tag):
        if "/branches/" in path:
            raise github.Unavailable("network")
        return transport(path, tag)

    exhausted = portfolio.batch(cfg, transport=fail_branch)
    assert portfolio.verify(exhausted, cfg)["status"] == "PARTIAL"
    cfg = portfolio.migrate(dict(owner="Ada", budget=20,
                                 repositories={f"repo{i}": i for i in range(1, 6)}))
    for item, limit in zip(cfg["portfolios"][0]["projects"], (2, 2, 1, 2, 2)):
        item["policy"] = dict(max_gets=limit)

    def unavailable(*_):
        raise github.Unavailable("network")

    stopped = portfolio.batch(cfg, transport=unavailable)
    assert portfolio.verify(stopped, cfg)["stopped"] == "network"
    assert stopped["results"][-1]["snapshot"] is None


def test_cli_migration_and_unknown_versions(tmp_path):
    source, dest = tmp_path / "config", tmp_path / "plan"
    old = dict(owner="Ada", repositories={"repo1": 1}, budget=6)
    source.write_text(json.dumps(old))
    assert cli.main(["migrate", str(source), "--output", str(dest)]) == 0
    assert core.read_json(source) == old and core.read_json(dest) == plan()
    assert cli.main(["policy", str(dest)]) == 0
    dest.write_text(json.dumps(dict(plan(), schema="pfgav-plan/2")))
    assert cli.main(["batch", str(dest), "--output", str(tmp_path / "result")]) == 2
    assert not (tmp_path / "result").exists()
