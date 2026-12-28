# SPDX-License-Identifier: AGPL-3.0-only
import hashlib
import json
from pathlib import Path

import pytest

from pfgav import cli, core, costs, github, measurement
from scripts import reference_audit
from test_pfgav_core import TAG, head, item, transport

SHA = "e" * 40
RUN = dict(id=7, repository={"id": 1, "private": False, "full_name": "Ada/repo1"},
           status="completed", run_attempt=2, head_sha=SHA)
RECEIPT = dict(repository_id=1, run_id=7, attempt=2, sha=SHA, currency="USD",
               amount_micros=100000, receipt_sha256="1" * 64)


def job(i):
    return dict(id=i, run_id=7, run_attempt=2, head_sha=SHA, status="completed",
                started_at="2026-01-01T00:00:00Z", completed_at="2026-01-01T00:00:03Z",
                conclusion="failure")


def actions(last=None, run=RUN):
    def get(path, tag):
        if path == "/repos/Ada/repo1":
            return item(), None
        if path.endswith("/runs/7"):
            return run, None
        assert "/attempts/2/jobs?" in path
        if path.endswith("page=1"):
            return {"total_count": 101, "jobs": [job(i) for i in range(1, 101)]}, None
        assert path.endswith("page=2")
        if isinstance(last, str):
            raise github.Unavailable(last)
        return {"total_count": 101, "jobs": [job(101) if last is None else last]}, None
    return github.GitHub(5, get)


def test_actions_measurement_keeps_failures_and_economics_separate(monkeypatch, tmp_path, capsys):
    result = costs.measure_run(actions(), "Ada/repo1", 7)
    assert result["status"] == "PASS" and result["requests"] == 4
    assert result["observed_job_seconds"] == 303 and result["billed"] is None
    assert costs.local_charge(result, None) is None
    assert costs.local_charge(result, RECEIPT) == {"currency": "USD", "amount_micros": 100000}
    with pytest.raises(ValueError):
        costs.local_charge(result, dict(RECEIPT, attempt=4))
    path = tmp_path / "bill.json"
    path.write_text(json.dumps(RECEIPT))
    monkeypatch.setattr(cli, "GitHub", lambda _: actions())
    assert cli.main(["costs", "Ada/repo1", "7", "--billing", str(path), "--json"]) == 0
    output = capsys.readouterr().out
    assert json.loads(output)["billed"] == "LOCAL_RECEIPT_MATCHED"
    assert all(s not in output for s in ("amount_micros", "USD", "receipt_sha256", "100000", "1" * 64))
    for change in ({"sha": "f" * 40}, {"run_id": 9}, {"attempt": 1}, {"repository_id": True},
                   {"amount_micros": -1}, {"currency": "$"}, {"receipt_sha256": "x"}, {"extra": 0}):
        with pytest.raises(ValueError):
            costs.measure_run(actions(), "Ada/repo1", 7, billing=dict(RECEIPT, **change))


@pytest.mark.parametrize("last,status", [
    ("restricted", "RESTRICTED"), ("rate_limit", "PARTIAL"), (job(9), "BLOCKED"),
    (dict(job(101), run_attempt=1), "BLOCKED"), (dict(job(101), started_at=None), "PARTIAL"),
    (dict(job(101), started_at="2027-01-01T00:00:04Z"), "PARTIAL"),
])
def test_actions_partial_total_never_authorizes_a_charge(last, status):
    result = costs.measure_run(actions(last), "Ada/repo1", 7, billing=RECEIPT)
    assert result["status"] == status and result["billed"] is None
    assert result["observed_job_seconds"] == 300 and result["completed_jobs"] == 100


def test_discovery_repeated_exact_page_and_quota():
    page = [item(i) for i in range(1, 101)]
    client = github.GitHub(10, lambda *_: (page, None))
    rows, issues = core.discover(client, "Ada", expected={r["name"]: r["id"] for r in page}, exact=True)
    assert len(rows) == 100 and client.requests == 2 and issues == {"identity", "incomplete"}
    client = github.GitHub(1, lambda *_: (page, None))
    result = core.audit(client, "Ada")
    assert result["issues"] == ["budget"] and result["coverage"]["verified"] == 0


def test_persistent_failure_circuit_and_independent_client(monkeypatch):
    monkeypatch.setattr(github.time, "sleep", lambda _: None)

    def interrupted(*_):
        raise github.Unavailable("network")

    client = github.GitHub(20, interrupted)
    scope = {f"repo{i}": i for i in range(1, 9)}
    result = core.audit(client, "Ada", expected=scope)
    assert result["requests"] == 6 and result["retries"] == 3 and client.stopped == "network"
    assert result["issues"] == ["network"]
    assert core.audit(github.GitHub(2, transport), "Ada")["status"] == "PASS"


def test_legacy_snapshot_roundtrip_and_revalidation(tmp_path):
    path = tmp_path / "audit.json"
    fresh = core.audit(github.GitHub(2, transport), "Ada")
    assert fresh["cache_hit_pct"] is None and fresh["elapsed_ms"] >= 0
    legacy = {k: v for k, v in fresh.items()
              if k not in {"elapsed_ms", "conditional", "cache_hit_pct", "retries", "digest"}}
    legacy.update(schema=1, policy=core.LEGACY, pgi=measurement.measure_v01(legacy["repositories"], True, []))
    path.write_text(json.dumps(dict(legacy, digest=core.digest(legacy))))
    assert core.load_snapshot(path)["pgi"]["interval"] == [10, 100]
    assert core.audit(github.GitHub(2, transport), "Ada", cache=path)["conditional"] == 0


def test_cache_attempts_failures_and_validator_conflicts(tmp_path, monkeypatch):
    monkeypatch.setattr(github.time, "sleep", lambda _: None)
    path = tmp_path / "audit.json"
    path.write_text(json.dumps(core.audit(github.GitHub(4, transport), "Ada")))

    def retry(endpoint, tag):
        if tag and client.requests == 2:
            raise github.Unavailable("network")
        return (github.UNCHANGED, tag) if tag else transport(endpoint, tag)

    client = github.GitHub(4, retry)
    result = core.audit(client, "Ada", cache=path)
    assert result["cache_hit_pct"] == 50 and result["conditional"] == 2 and result["retries"] == 1
    assert result["pgi"]["metrics"][3]["state"] == "OBSERVED"

    def changed(endpoint, tag):
        return (github.UNCHANGED, TAG.replace("a", "b")) if tag else transport(endpoint, tag)

    bad = core.audit(github.GitHub(4, changed), "Ada", cache=path)
    assert bad["cache_hit_pct"] == 0 and bad["repositories"][0]["sha"] is None
    for update in ({"conditional": 0}, {"retries": 2}, {"cache_hit_pct": 99}, {"elapsed_ms": True}):
        tampered = dict(result, **update)
        del tampered["digest"]
        path.write_text(json.dumps(dict(tampered, digest=core.digest(tampered))))
        with pytest.raises(ValueError):
            core.load_snapshot(path)


def test_reference_cohort_and_input_drift(tmp_path):
    rows = core.read_json(reference_audit.COHORT)
    assert len({r["id"] for r in rows}) == len(rows) >= 5
    assert len({r["language"] for r in rows if r["language"]}) >= 3
    assert {r["profile"] for r in rows} >= {"public", "archived"}
    spec = dict(rows[0], target="Ada/repo1", id=1)
    sample = dict(item(), full_name="Ada/repo1", size=1, language=None)
    sample["owner"]["type"] = "User"

    def observe(path, tag):
        return (head(), TAG) if "/branches/" in path else (sample, None)

    assert reference_audit.sample(spec, tmp_path, github.GitHub(5, observe))["status"] == "PASS"
    spec["id"] = 99
    assert reference_audit.sample(spec, tmp_path, github.GitHub(1, observe))["status"] == "BLOCKED"


def test_knowledge_frozen_at_foundation():
    root = Path(__file__).resolve().parents[1] / "docs/foundation/experience"
    frozen = core.read_json(root.parent.parent / "empiricism/knowledge.json")
    assert frozen["status"] == "DEFERRED_INDEFINITELY" and frozen["release_gate"] is False
    assert len(core.read_json(root / "candidates.json")["candidates"]) == 9
    assert {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in root.iterdir()} == frozen["sha256"]


def test_publication_workflow_is_isolated_and_pinned():
    import re
    import yaml

    root = Path(__file__).resolve().parents[1]
    template = root / ".github/workflows/publish-pypi.yml"
    flow = yaml.load(template.read_text(), Loader=yaml.BaseLoader)
    assert list(flow["on"]) == ["workflow_dispatch"] and flow["permissions"] == {}
    assert set(flow["jobs"]) == {"verify", "publish"}
    verify, publish = flow["jobs"]["verify"], flow["jobs"]["publish"]
    assert verify["permissions"] == {"contents": "read"} and "github.ref_protected" in verify["if"]
    assert publish["needs"] == "verify" and publish["environment"] == "pypi"
    assert publish["permissions"] == {"id-token": "write"}
    assert [step["uses"].split("@")[0] for step in publish["steps"]] == [
        "actions/download-artifact", "pypa/gh-action-pypi-publish"]
    assert all(re.fullmatch(r"[a-zA-Z0-9_./-]+@[0-9a-f]{40}", step["uses"])
               for job in flow["jobs"].values() for step in job["steps"] if "uses" in step)
    assert "secrets." not in template.read_text()


def test_product_matrix_requires_real_inputs_and_separate_readbacks():
    import re

    doc = (reference_audit.COHORT.parent / "README.md").read_text(encoding="utf-8")
    assert tuple(re.findall(r"^\| (E\d+) \|", doc, re.M)) == core.EMPIRICISM
    f, e = dict.fromkeys(core.FOUNDATION, "PASS"), dict.fromkeys(core.EMPIRICISM, "PASS")
    assert core.release_status(f, e)["distribution"] == "VERIFIED"
    with pytest.raises(ValueError):
        core.release_status(f, {})
    for gate in (*f, *e):
        group = f if gate in f else e
        for state in ("FAIL", "BLOCKED", "UNKNOWN"):
            group[gate] = state
            result = core.release_status(f, e)
            assert result["distribution"] == "BLOCKED"
            assert (result["candidate"] == "ELIGIBLE") is (gate in {"E09", "E10"})
        group[gate] = "PASS"
