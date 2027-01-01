# SPDX-License-Identifier: AGPL-3.0-only
import json
from pathlib import Path
import re

import pytest
import yaml

from pfgav import core, github, measurement
from scripts import reference_audit as suite

TAG = 'W/"' + "f" * 64 + '"'


def transport(*, validator=TAG, duplicate=False, drift=False, size=0):
    specs = {r["target"]: r for r in suite.select(None)}

    def get(path, etag):
        if path.startswith("/users/"):
            number = 1 if duplicate else int(path[-1])
            return [dict(id=number, owner={"login": path.split("/")[2]},
                         private=False, visibility="public")], None
        spec = specs["/".join(path.split("/")[2:4])]
        if "/branches/" in path:
            if etag and not drift:
                return github.UNCHANGED, etag
            return dict(name="main", protected=False, commit={"sha": ("a" if etag else "b") * 40}), validator
        name, repo = spec["target"].split("/")
        return dict(id=spec["id"], name=repo, full_name=spec["target"], visibility="public", private=False,
                    owner=dict(login=name, id=1, type=spec["owner_type"]), language=spec["language"],
                    default_branch="main", archived=spec["profile"] == "archived", size=size,
                    stargazers_count=size, pushed_at="2000-01-01T00:00:00Z", description="EXCLUDED"), None

    return get


def test_anonymous_groups_and_roundtrip(tmp_path):
    folders = []
    for group in suite.GROUPS:
        out = tmp_path / str(group)
        data = suite.collect(out, group, github.GitHub(30, transport()), True)
        folders.append(out)
        assert data["passed"] and data["requests"] == 22 and suite.replay(out) == data
        assert data["summary"]["cold"]["gaps"]["M04"] == 4
        assert data["summary"]["warm"]["gaps"]["M04"] == 0
        assert data["summary"]["warm"]["cost"]["reused"] == 4
        assert "EXCLUDED" not in (out / "cohort.json").read_text()
        for row in data["samples"]:
            for phase in row["observations"]:
                dimensions = phase["dimensions"]
                assert tuple(dimensions) == suite.INDICATORS
                assert dimensions["M01"]["scope"] == "NO_DECLARED_CONTROL"
                for key in measurement.LOCAL:
                    assert dimensions[key]["scope"] == "LOCAL_RECEIPT_REQUIRED"
                    assert dimensions[key]["state"] == "UNKNOWN" and dimensions[key]["percent"] is None
    combined = suite.combine(folders[::-1])
    assert combined["requests"] == 66 and combined["pagination_requests"] == 6
    assert combined["summary"]["matched"] == 12
    assert suite.main([str(folders[0]), "--combine", str(folders[1]), str(folders[2])]) == 0
    with pytest.raises(ValueError):
        suite.combine([folders[0], folders[1], folders[1]])


def test_missing_validator_size_and_popularity_are_not_failures(tmp_path):
    results = []
    for size in (0, 10_000_000):
        out = tmp_path / str(size)
        data = suite.collect(out, 3, github.GitHub(20, transport(validator=None, size=size)))
        assert data["passed"] and data["requests"] == 20
        assert data["summary"]["warm"]["gaps"]["M04"] == 4
        assert "stargazers" not in json.dumps(data)
        assert "score" not in json.dumps(data)
        results.append([x["observations"][1]["dimensions"] for x in data["samples"]])
    assert results[0] == results[1]


def test_partial_evidence_and_scope_conflicts_never_pass(tmp_path):
    for key, budget, source in [("changed", 30, transport(drift=True)), ("cutoff", 2, transport()),
                                ("repeated", 30, transport(duplicate=True))]:
        folder = tmp_path / key
        data = suite.collect(folder, 1, github.GitHub(budget, source), True)
        assert not data["passed"] and data["requests"] <= budget
        if key == "changed":
            assert all(r["reason"] == "revision_changed" for r in data["samples"])
        elif key == "cutoff":
            assert data["samples"][0]["observations"][0]["dimensions"]["M07"]["state"] == "FAIL"
        else:
            assert data["pagination"]["reason"] == "identity"
        with pytest.raises(ValueError):
            suite.replay(folder)


def test_throttling_stays_visible_and_stops_requests(tmp_path):
    def limited(path, tag):
        raise github.Unavailable("rate_limit")

    result = suite.collect(tmp_path / "limited", 2, github.GitHub(30, limited), True)
    assert not result["passed"] and result["requests"] == 1
    assert all(row["reason"] == "rate_limit" for row in result["samples"])
    assert result["summary"]["measured"] == 0 and result["summary"]["size_range_kib"] is None


def test_replay_recomputes_dimensions_and_binds_receipts(tmp_path):
    folder = tmp_path / "bound"
    result = suite.collect(folder, 2, github.GitHub(30, transport()), True)
    path = folder / "cohort.json"
    row = result["samples"][0]
    original = path.read_bytes()
    row["observations"][0]["dimensions"]["M06"]["state"] = "PASS"
    path.write_text(json.dumps(dict(result, digest=core.digest(result))), encoding="utf-8")
    with pytest.raises(ValueError):
        suite.replay(folder)
    path.write_bytes(original)
    (folder / f"{row['id']}-cold.json").write_bytes((folder / f"{row['id']}-warm.json").read_bytes())
    with pytest.raises(ValueError):
        suite.replay(folder)


def test_workflow_only_reads_protected_main():
    source = (Path(__file__).resolve().parents[1] / ".github/workflows/reference.yml").read_text(encoding="utf-8")
    flow = yaml.load(source, Loader=yaml.BaseLoader)
    assert list(flow["on"]) == ["workflow_dispatch"] and flow["permissions"] == {"contents": "read"}
    assert list(flow["jobs"]) == ["reference"]
    job = flow["jobs"]["reference"]
    assert "github.ref == 'refs/heads/main'" in job["if"] and "github.ref_protected" in job["if"]
    assert job["strategy"]["matrix"]["group"] == ["1", "2", "3"]
    assert job["strategy"]["fail-fast"] == "false"
    assert "permissions" not in job and "secrets." not in source and "github.token" not in source
    assert job["steps"][0]["with"]["persist-credentials"] == "false"
    assert job["steps"][-1]["if"] == "always()"
    assert all(re.fullmatch(r"actions/(checkout|upload-artifact)@[a-f0-9]{40}", step["uses"])
               for step in job["steps"] if "uses" in step)


def test_public_pages_check_targets_the_dispatched_revision():
    path = Path(__file__).resolve().parents[1] / ".github/workflows/reference.yml"
    steps = yaml.load(path.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)["jobs"]["reference"]["steps"]
    checks = [s for s in steps if "test_public_pages" in s.get("run", "")]
    assert len(checks) == 1
    assert checks[0]["if"] == "matrix.group == 1"
    assert checks[0]["env"] == {"PFGAV_CHECK_PAGES_SHA": "${{ github.sha }}"}
    assert "continue-on-error" not in checks[0]
