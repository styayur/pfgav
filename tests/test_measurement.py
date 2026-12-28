# SPDX-License-Identifier: AGPL-3.0-only
"""Synthetic evidence exercises the PGI rules. It makes no live assurance claim."""

from copy import deepcopy
from datetime import timedelta
import json

import pytest

from pfgav import cli, core, github, measurement

HEAD = "a" * 40
INPUTS = "e" * 64
ROW = dict(id=1, profile="software", archived=False, protected=True)


def test_missing_observations_have_no_score():
    data = measurement.measure([], False, ["rate_limit"])
    assert data["version"] == "0.2" and not {"score", "interval"} & data.keys()
    assert data["risks"] == [] and data["coverage"] == 0
    assert tuple(data["gaps"]) == measurement.PRINCIPLES
    assert set(data["maturity"].values()) == {None}
    assert set(data["credibility"].values()) == {"UNKNOWN"}
    for metric in data["metrics"]:
        assert metric["confidence"] == metric["state"] == "UNKNOWN"
        assert metric["percent"] is metric["passed"] is metric["failed"] is None


def test_scope_and_incomplete_counterexamples_are_independent():
    rows = [ROW, dict(ROW, id=2, archived=True, protected=False),
            dict(ROW, id=3, profile="documentation", protected=False)]
    data = measurement.measure(rows, True, [])
    assert data["metrics"][0]["expected"] == 1
    assert data["metrics"][0]["confidence"] == "SCOPED"
    assert data["coverage"] == 20 and data["risks"] == []
    assert measurement.measure(rows[1:], True, [])["metrics"][0]["reason"] == "no_applicable_profile"
    rows.extend([dict(ROW, id=4, protected=False), dict(ROW, id=5, protected=None)])
    data = measurement.measure(rows, False, ["network"])
    first = data["metrics"][0]
    assert data["risks"] == ["P01"] and "P01" in data["gaps"]
    assert first["failed_units"] == [4] and first["missing_units"] == [5]
    assert first["observed"] == 2 and first["confidence"] == "LIMITED"
    assert first["expected"] is first["percent"] is data["maturity"]["P01"] is None
    assert data["metrics"][6]["state"] == "UNKNOWN"
    exhausted = measurement.measure(rows, False, ["budget"])
    assert exhausted["risks"] == ["P01", "P07"] and exhausted["maturity"]["P07"] == 0


@pytest.mark.parametrize("hits,percent", [(0, 0), (1, 33.33), (3, 100)])
def test_reuse_has_no_maturity_or_risk_interpretation(hits, percent):
    data = measurement.measure([ROW], True, [], eligible=3, reused=hits)
    cache = data["metrics"][3]
    assert cache["state"] == "OBSERVED" and cache["percent"] == percent
    assert cache["hits"] == hits and cache["observed"] == 3
    assert data["maturity"]["P04"] is None and data["coverage"] == 30 and not data["risks"]
    for eligible, reused in ((0, 1), (1, -1), (False, 0), (3, 0.5)):
        with pytest.raises(ValueError):
            measurement.measure([], False, [], eligible=eligible, reused=reused)


def test_legacy_isolated_from_current_measurement():
    old = measurement.measure_v01([dict(ROW, protected=False)], True, [])
    assert old["version"] == "0.1" and old["score"] == 50 and old["interval"] == [10, 90]
    assert sum(m["implemented"] for m in old["metrics"]) == 2


@pytest.mark.parametrize("rows", [
    [dict(ROW, protected=False), ROW], [dict(ROW, protected="false")],
    [dict(ROW, protected=None)], [dict(ROW, archived=1)],
])
def test_direct_observations_reject_duplicates_and_ambiguous_counts(rows):
    with pytest.raises(ValueError):
        measurement.measure(rows, True, [])


@pytest.fixture
def snapshot(tmp_path):
    def transport(path, tag):
        if "/branches/" in path:
            return {"name": "main", "protected": True, "commit": {"sha": HEAD}}, '"' + "a" * 32 + '"'
        return dict(name="example", id=1, owner=dict(login="Ada", id=11), private=False,
                    visibility="public", archived=False, default_branch="main"), None

    data = core.audit(github.GitHub(60, transport), "Ada", "example", profiles={"example": "software"})
    path = tmp_path / "audit.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return core.load_snapshot(path)


def bind(evidence):
    evidence["manifest_digest"] = core.digest([1, HEAD, evidence["manifest"]])
    return evidence


@pytest.fixture
def evidence(snapshot):
    stamp = snapshot["observed_at"]
    cases = {
        "M02": ({}, dict(observer_connected=False, outcome="success", candidate_sha256="b" * 64)),
        "M03": (dict(role="observer", allowed=["issues:read"]), dict(effective=["issues:read"])),
        "M05": (dict(injected="restricted"), dict(reported="RESTRICTED")),
        "M06": (dict(due=stamp, window_seconds=30),
                dict(started=stamp, run_id=202, event="schedule", attempt=1, outcome="success")),
        "M08": (dict(inputs_sha256=INPUTS),
                dict(inputs_sha256=INPUTS, baseline_ok=True, outage_injected=True, after_ok=True)),
        "M09": (dict(limit_ms=100), dict(elapsed_ms=100, stopped=True)),
        "M10": (dict(inputs_sha256=INPUTS),
                dict(inputs_sha256=INPUTS, baseline_ok=True, detached=True, after_ok=True)),
    }
    manifest = {m: {"case": plan} for m, (plan, _) in cases.items()}
    receipts = [dict(indicator=m, unit="case", observed_at=stamp, receipt_sha256=core.digest(m),
                     facts=facts) for m, (_, facts) in cases.items()]
    return bind(dict(version="0.2", audit_digest=snapshot["digest"], repository_id=1, sha=HEAD,
                     manifest=manifest, receipts=receipts))


def receipt(evidence, indicator):
    return next(r for r in evidence["receipts"] if r["indicator"] == indicator)


def test_local_receipts_are_limited_and_cannot_override_direct_evidence(snapshot, evidence):
    original = deepcopy(snapshot)
    data = measurement.evaluate(snapshot, evidence)
    assert snapshot == original
    assert data["coverage"] == 90 and data["risks"] == [] and data["gaps"] == ["P04"]
    assert data["manifest_digest"] == evidence["manifest_digest"]
    assert data["evidence_digest"] == core.digest(evidence)
    for metric in data["metrics"]:
        if metric["indicator"] in measurement.LOCAL:
            assert metric["percent"] == 100 and metric["state"] == "PASS"
            assert metric["confidence"] == "LIMITED" and metric["credibility"] == "LOCAL"
        else:
            assert metric in original["pgi"]["metrics"]


def test_ten_observed_dimensions_remain_independent(tmp_path, snapshot, evidence):
    def revalidate(path, tag):
        if tag:
            return github.UNCHANGED, tag
        return dict(name="example", id=1, owner=dict(login="Ada", id=11), private=False,
                    visibility="public", archived=False, default_branch="main"), None

    path = tmp_path / "audit.json"
    updated = core.audit(github.GitHub(60, revalidate), "Ada", "example",
                         profiles={"example": "software"}, cache=path)
    path.write_text(json.dumps(updated), encoding="utf-8")
    current = core.load_snapshot(path)
    assert current["digest"] != snapshot["digest"]
    with pytest.raises(ValueError):
        measurement.evaluate(current, evidence)
    evidence["audit_digest"] = current["digest"]
    receipt(evidence, "M08")["facts"]["after_ok"] = False
    data = measurement.evaluate(current, evidence)
    assert data["coverage"] == 100 and data["gaps"] == [] and data["risks"] == ["P08"]
    assert data["maturity"]["P04"] is None and data["metrics"][3]["hits"] == 1
    assert "score" not in data and current["release_eligibility"] == "UNKNOWN"


def test_cli_score_does_not_amend_audit_or_change_exit_status(tmp_path, snapshot, evidence, capsys):
    receipt(evidence, "M05")["facts"]["reported"] = "PASS"
    entry = tmp_path / "receipts.json"
    entry.write_text(json.dumps(evidence), encoding="utf-8")
    args = ["score", str(tmp_path / "audit.json"), "--evidence", str(entry), "--json"]
    assert cli.main(args) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["risks"] == ["P05"] and report["status"] == "PASS"
    assert core.load_snapshot(tmp_path / "audit.json") == snapshot
    entry.write_text('{"manifest":{},"manifest":{}}', encoding="utf-8")
    assert cli.main(args) == 2
    assert json.loads(capsys.readouterr().out)["status"] == "INVALID"


def test_schedule_rejects_stale_run_and_charges_lateness(snapshot, evidence):
    period = evidence["manifest"]["M06"]["case"]
    past = core.instant(snapshot["observed_at"]) - timedelta(seconds=31)
    period["due"] = past.strftime("%Y-%m-%dT%H:%M:%SZ")
    assert measurement.evaluate(snapshot, bind(evidence))["risks"] == ["P06"]
    period["due"] = receipt(evidence, "M06")["facts"]["started"] = "2000-01-01T00:00:00Z"
    with pytest.raises(ValueError):
        measurement.evaluate(snapshot, bind(evidence))


@pytest.mark.parametrize("indicator,change", [
    ("M02", dict(outcome="failure", candidate_sha256=None)),
    ("M03", dict(effective=["issues:write"])), ("M03", dict(effective=["contents:read"])),
    ("M05", dict(reported="PASS")), ("M05", dict(reported="OMITTED")),
    ("M06", dict(attempt=2)), ("M06", dict(event="workflow_dispatch")),
    ("M06", dict(outcome="cancelled")), ("M08", dict(after_ok=False)),
    ("M09", dict(elapsed_ms=101)), ("M09", dict(stopped=False)), ("M10", dict(after_ok=False)),
])
def test_any_failed_case_is_a_risk(snapshot, evidence, indicator, change):
    receipt(evidence, indicator)["facts"].update(change)
    data = measurement.evaluate(snapshot, evidence)
    principle = "P" + indicator[1:]
    assert data["risks"] == [principle] and data["maturity"][principle] == 0
    assert data["metrics"][int(indicator[1:]) - 1]["failed_units"] == ["case"]


def test_partial_evidence_preserves_risk_and_fixed_population(snapshot, evidence):
    evidence["manifest"]["M05"].update(other=dict(injected="network"))
    receipt(evidence, "M05")["facts"]["reported"] = "PASS"
    receipt(evidence, "M09")["facts"].update(elapsed_ms=99, stopped=False)
    data = measurement.evaluate(snapshot, bind(evidence))
    assert data["coverage"] == 70 and data["gaps"] == ["P04", "P05", "P09"]
    assert data["risks"] == ["P05"] and data["maturity"]["P05"] is None
    assert data["metrics"][4]["missing_units"] == ["other"]
    another = dict(receipt(evidence, "M05"), unit="other", facts=dict(reported="UNKNOWN"),
                   receipt_sha256=core.digest("other"))
    evidence["receipts"].append(another)
    data = measurement.evaluate(snapshot, evidence)
    assert data["maturity"]["P05"] == 50 and data["risks"] == ["P05"]


def test_grant_limits_include_observer_constraint(snapshot, evidence):
    evidence["manifest"]["M03"]["case"]["allowed"] = ["issues:admin"]
    receipt(evidence, "M03")["facts"]["effective"] = ["issues:write"]
    assert measurement.evaluate(snapshot, bind(evidence))["risks"] == ["P03"]
    evidence["manifest"]["M03"]["case"]["role"] = "executor"
    assert measurement.evaluate(snapshot, bind(evidence))["risks"] == []


@pytest.mark.parametrize("indicator,change", [
    ("M02", dict(observer_connected=True)), ("M02", dict(candidate_sha256=None)),
    ("M03", dict(effective=["issues:read", "issues:admin"])),
    ("M05", dict(reported="")), ("M06", dict(attempt=True)),
    ("M08", dict(baseline_ok=False)), ("M08", dict(outage_injected=False)),
    ("M09", dict(elapsed_ms=-1)), ("M10", dict(detached=False)),
    ("M10", dict(inputs_sha256="0" * 64)),
])
def test_invalid_or_unmatched_local_receipts(snapshot, evidence, indicator, change):
    receipt(evidence, indicator)["facts"].update(change)
    with pytest.raises(ValueError):
        measurement.evaluate(snapshot, evidence)


@pytest.mark.parametrize("field,value", [
    ("audit_digest", "0" * 64), ("version", "0.1"), ("repository_id", True),
    ("repository_id", 2), ("sha", "0" * 40), ("manifest_digest", "0" * 64), ("score", 100),
])
def test_no_rebinding_or_extra_keys(snapshot, evidence, field, value):
    evidence[field] = value
    with pytest.raises(ValueError):
        measurement.evaluate(snapshot, evidence)


@pytest.mark.parametrize("attack", [
    "duplicate", "duplicate_proof", "duplicate_run", "extra_case", "manifest_change",
    "unknown_plan", "direct_override", "stale", "future", "malformed_proof", "amended_snapshot",
])
def test_reject_replay_or_conflicting_inputs(snapshot, evidence, attack):
    item = receipt(evidence, "M06")
    if attack == "duplicate":
        evidence["receipts"].append(deepcopy(item))
    elif attack == "duplicate_proof":
        item["receipt_sha256"] = receipt(evidence, "M03")["receipt_sha256"]
    elif attack == "duplicate_run":
        evidence["manifest"]["M06"]["extra"] = evidence["manifest"]["M06"]["case"]
        evidence["receipts"].append(dict(item, unit="extra", receipt_sha256=core.digest("extra")))
        bind(evidence)
    elif attack == "extra_case":
        item["unit"] = "unplanned"
    elif attack == "manifest_change":
        evidence["manifest"]["M09"]["case"]["limit_ms"] += 1
    elif attack == "unknown_plan":
        evidence["manifest"]["M09"]["extra"] = {}
        bind(evidence)
    elif attack == "direct_override":
        evidence["manifest"]["M01"] = {"branch": {}}
        bind(evidence)
    elif attack in ("stale", "future"):
        delta = timedelta(days=-1 if attack == "stale" else 1)
        item["observed_at"] = (core.now() + delta).strftime("%Y-%m-%dT%H:%M:%SZ")
    elif attack == "malformed_proof":
        item["receipt_sha256"] = "not-a-digest"
    else:
        snapshot["pgi"]["metrics"][0]["state"] = "FAIL"
    with pytest.raises(ValueError):
        measurement.evaluate(snapshot, evidence)
