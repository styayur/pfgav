import hashlib
import io
import json
from datetime import datetime, timezone
from pathlib import Path
import sys
from zipfile import ZipFile

import pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from autonomy import CENTRAL, SERVICES, classify_issue, finalize, review_policy, summarize
from incremental import checkpoint, previous_audit, restore, verified_archive

HEAD = "a" * 40
NOW = datetime(2026, 12, 27, 12, tzinfo=timezone.utc)


def sample():
    ok = dict(count=0)
    service = dict(full_name=CENTRAL, fork=False, archived=False, default_branch_sha=HEAD,
                   codeql_coverage=dict(status="SUCCESS"), code_scanning_alerts=ok,
                   dependabot_alerts=ok, workflows=[], branch_protection="absent")
    app = dict(service, full_name="styayur/example", workflows=[dict(id=42)])
    rows = []
    for wid, name in enumerate(SERVICES, 1):
        service["workflows"].append(dict(id=wid))
        rows.append(dict(repository=CENTRAL, category="governance", id=wid, run_id=wid, sha=HEAD,
                         path=".github/workflows/" + name, state="active", outcome="success", signals=[],
                         schedule="2026-12-27T02:30:00Z", observed="2026-12-27T06:00:00Z",
                         next_due="2026-12-28T01:00:00Z", classification=None))
    rows.append(dict(repository=app["full_name"], id=42, path="product", classification=None, category="owned"))
    return dict(inventory=dict(repositories=[service, app], meta=dict(repo_count=2, errors=[], status="COMPLETE")),
                rows=rows, controls={CENTRAL: "VERIFIED", app["full_name"]: "VERIFIED"}, pages={},
                sources={i: {"status": "verified"} for i in range(3)}, collection_errors=[], now=NOW)


def test_independent_axes_and_missing_observations(monkeypatch):
    monkeypatch.delenv("GITHUB_RUN_ID", raising=False)
    args = sample()
    result = summarize(**args)
    assert result["governance"] == "OPERATIONAL" and result["portfolio_health"] == "HEALTHY"
    args["rows"][-1]["classification"] = "ACTIVE_FAILURE"
    args["inventory"]["repositories"][1].update(upstream_pending=True, dependabot_alerts=dict(count=1))
    result = summarize(**args)
    assert result["governance"] == "OPERATIONAL" and result["audit_coverage"] == "COMPLETE"
    assert result["external_dependencies"] == "PENDING" and result["portfolio_health"] == "DEGRADED"
    args["collection_errors"].append("runs")
    assert summarize(**args)["governance"] == "BLOCKED"
    args["collection_errors"].clear()
    args["rows"].pop()
    assert summarize(**args)["audit_coverage"] == "PARTIAL"


@pytest.mark.parametrize("change", [dict(outcome="failure"), dict(state="disabled_manually"),
                                   dict(signals=["missing_run_artifact"]), dict(next_due=None),
                                   dict(observed="2026-12-13T00:00:00Z"), dict(run_id=None)])
def test_current_governance_fault_is_fatal(change):
    args = sample()
    args["rows"][1].update(change)
    assert summarize(**args)["governance"] == "BLOCKED"


def test_owner_waiver_never_overrides_native_rules():
    repo = sample()["inventory"]["repositories"][1]
    assert review_policy(repo, []) == "ACCEPTED_EXCEPTION"
    rule = dict(type="pull_request", parameters=dict(required_approving_review_count=1))
    assert review_policy(repo, [rule]) == "NATIVE_REVIEW_REQUIRED"
    assert review_policy(dict(repo, classic_reviews=rule["parameters"]), []) == "NATIVE_REVIEW_REQUIRED"
    assert review_policy(dict(repo, fork=True), []) == "NOT_APPLICABLE"
    assert review_policy(dict(repo, restricted_rules=True), {}) == "UNKNOWN_RESTRICTED"
    assert review_policy(repo, {}) == "EVIDENCE_PENDING"


def test_history_is_bound_to_reviewed_attempt_directory_head_and_current_alerts():
    repo = dict(full_name="styayur/trucli", dependabot_alerts={"count": 0})
    row = dict(kind="dependabot", failed_updates=["url"], failed_update_ids=[51496290915],
               current_update_failure=False, signals=["dependabot_directory_failure"], outcome="failure",
               status="FAILED")
    assert classify_issue(row, repo) == "HISTORICAL_FAILURE" and row["status"] == "FAILED"
    for change in (dict(current_update_failure=True), dict(failed_update_ids=[1]),
                   dict(failed_updates=["one", "two"]), dict(failed_update_ids=[])):
        assert classify_issue(dict(row, **change), repo) == "ACTIVE_FAILURE"
    for count in (1, None):
        assert classify_issue(row, dict(repo, dependabot_alerts=dict(count=count))) == "ACTIVE_FAILURE"


def test_no_self_attestation(monkeypatch):
    args = sample()
    args["rows"][0]["outcome"] = "in_progress"
    monkeypatch.setenv("GITHUB_RUN_ID", "1")
    result = dict(summarize(**args), run_id=1)
    assert result["governance"] == "VERIFYING"
    receipt = dict(id=1, run_attempt=2, head_sha=HEAD, head_branch="main", head_repository=dict(full_name=CENTRAL),
                   path=".github/workflows/portfolio-audit.yml", event="workflow_dispatch",
                   status="completed", conclusion="success")
    artifact = dict(expired=False, size_in_bytes=5, name="portfolio-audit-1-2")
    assert finalize(receipt, result, HEAD, artifact)["governance"] == "OPERATIONAL"
    for patch in (dict(event="pull_request"), dict(conclusion="failure"), dict(status="in_progress"),
                  dict(head_sha="b"*40), dict(run_attempt=1), dict(id=2)):
        with pytest.raises(ValueError):
            finalize(dict(receipt, **patch), result, HEAD, artifact)
    with pytest.raises(ValueError):
        finalize(receipt, result, HEAD, dict(artifact, expired=True))


def test_prior_success_cannot_stand_in_for_current_audit(monkeypatch):
    monkeypatch.setenv("GITHUB_RUN_ID", "999")
    assert summarize(**sample())["governance"] == "BLOCKED"


def test_restricted_rule_visibility_does_not_discard_failures():
    row = dict(kind="other", controls="UNKNOWN_RESTRICTED", outcome="success", status="HEALTHY", signals=[])
    assert classify_issue(row, {}) == "UNKNOWN_RESTRICTED"
    assert classify_issue(dict(row, outcome="failure", status="FAILED"), {}) == "ACTIVE_FAILURE"


def test_immutable_checkpoint_bounds_and_invalidation():
    repo = dict(id=1, default_branch="main", default_branch_sha=HEAD, files={
        "x": dict(type="file", size=5, sha="b"*40, content="PRIVATE_MARKER"), "y": dict(status="absent")},
        workflows=[dict(id=3, path="old")])
    saved = {"1": checkpoint(repo, ["x", "y"], {"old": dict(status="ABSENT", commit_sha=HEAD)})}
    assert "PRIVATE_MARKER" not in json.dumps(saved) and HEAD not in json.dumps(saved)
    docs, retired = restore(saved, repo, ["x", "y"])
    assert docs["x"]["size"] == 5 and docs["y"]["_category"] == "NOT_FOUND" and retired == {3}
    for change in (dict(default_branch_sha="c"*40), dict(workflows=[]), dict(id=2)):
        assert restore(saved, dict(repo, **change), ["x", "y"]) == ({}, set())
    assert restore(saved, repo, ["y", "x"]) == ({}, set())


def test_artifact_origin_and_integrity(monkeypatch):
    import incremental
    monkeypatch.setenv("GITHUB_REPOSITORY", CENTRAL)
    monkeypatch.setenv("GITHUB_REF", "refs/heads/main")
    buffer = io.BytesIO()
    with ZipFile(buffer, "w") as zipfile:
        zipfile.writestr("checkpoint.json", "{}")
        zipfile.writestr("automation-health.json", "[]")
    blob = buffer.getvalue()
    monkeypatch.setattr(incremental.subprocess, "check_output", lambda *args, **kwargs: blob)
    run = dict(id=1, run_attempt=1, head_branch="main", head_repository=dict(full_name=CENTRAL),
               path=".github/workflows/portfolio-audit.yml", event="schedule", conclusion="success",
               created_at=datetime.now(timezone.utc).isoformat(), status="completed")
    artifact = dict(id=2, name="portfolio-audit-1-1", expired=False, size_in_bytes=len(blob),
                    digest="sha256:" + hashlib.sha256(blob).hexdigest())
    def read(path):
        return dict(workflow_runs=[run], artifacts=[artifact])
    assert previous_audit(read)["run"] == 1
    run["event"] = "pull_request"
    assert previous_audit(read) == {}
    with pytest.raises(ValueError):
        verified_archive(dict(artifact, digest="corrupt"))
