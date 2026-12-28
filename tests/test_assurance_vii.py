# SPDX-License-Identifier: AGPL-3.0-only
from datetime import datetime, timezone
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import assurance_vii as monitor
from audit_portfolio import api_error


def test_untrusted_baseline_is_rejected_before_parsing(tmp_path):
    archive = tmp_path / "baseline.zip"
    archive.write_bytes(b"not the reviewed file")
    with pytest.raises(ValueError, match="Foundation archive"):
        monitor.baseline(archive)


def test_read_denial_cannot_become_an_empty_result():
    assert monitor.alerts([])["count"] == 0
    item = dict(number=7, state="open", security_advisory=dict(ghsa_id="A", severity="high"),
                security_vulnerability=dict(first_patched_version=None), updated_at="2026-01-01")
    assert monitor.alerts([item])["count"] == 1
    for result in (api_error("disabled", "DISABLED", 1, 403), None, {}, [item, item], [{}]):
        assert monitor.alerts(result)["count"] is None


def test_fix_and_withdrawal_require_reassessment():
    advisory = dict(ghsa_id=monitor.ADVISORY, withdrawn_at=None, vulnerabilities=[])
    assert monitor.advisory_status(advisory) == "UNKNOWN"
    impact = dict(package=dict(name="Pillow", ecosystem="pip"), first_patched_version=None)
    advisory["vulnerabilities"].append(impact)
    assert monitor.advisory_status(advisory) == "NO_LISTED_FIX"
    advisory["vulnerabilities"].append(dict(impact, first_patched_version="1"))
    assert monitor.advisory_status(advisory) == "UNKNOWN"
    advisory["vulnerabilities"].pop(0)
    assert monitor.advisory_status(advisory) == "RETEST_NATIVE"
    assert monitor.advisory_status(dict(advisory, withdrawn_at="2026-01-01")) == "REASSESS_WITHDRAWAL"


def test_identity_conflicts_and_merges_never_authorize_deletion():
    branches = [dict(name=n, commit=dict(sha=n), protected=False) for n in ("main", "topic")]
    pr = dict(number=10, state="closed", merged_at="2026-01-01", merge_commit_sha="main",
              head=dict(ref="topic", sha="topic", repo=dict(id=8)), base=dict(ref="main", repo=dict(id=8)))
    for refs, pulls, state in [
        (branches, [pr], "MERGED_MATCH"),
        (branches[:1], [pr], "REF_ABSENT"),
        (branches, [dict(pr, merged_at=None)], "UNRESOLVED"),
        (branches, [dict(pr, head=dict(pr["head"], sha="changed"))], "UNRESOLVED"),
        (branches, [dict(pr, head=dict(pr["head"], repo=dict(id=9)))], "UNRESOLVED"),
        (branches, [pr, dict(pr, number=11)], "UNRESOLVED"),
        (branches, [pr, dict(pr, number=11, state="open", merged_at=None)], "IN_USE"),
    ]:
        entry, = monitor.branch_review(refs, pulls, 8, "main")
        assert entry["state"] == state
        assert entry["cleanup_authorized"] is False


def test_dispatch_does_not_fill_missing_cron_or_push(monkeypatch):
    import base64

    wf = dict(id=8, state="active", path=".github/workflows/c.yml", created_at="2025-01-01T00:00:00Z")
    run = dict(workflow_id=8, id=1, head_branch="main", head_sha="abc", event="workflow_dispatch",
               created_at="2026-01-01T00:03:00Z", conclusion="success", run_attempt=1)

    def read(args):
        if "contents" in args[0]:
            return dict(content=base64.b64encode(b"on:\n  schedule:\n    - cron: '0 0 * * *'"))
        if "/runs?" in args[0]:
            return dict(workflow_runs=[run])
        return wf

    monkeypatch.setattr(monitor, "gh_json", read)
    now = datetime(2026, 1, 1, 12, tzinfo=timezone.utc)
    for kind, event in [("SCHEDULED_GOVERNANCE", "schedule"), ("REQUIRED_CI", "push")]:
        row = dict(workflow_id=8, expectation=kind)
        run["event"] = "workflow_dispatch"
        assert monitor.recheck("", row, "main", "abc", now)["state"] == "NOT_VERIFIED"
        run["event"] = event
        assert monitor.recheck("", row, "main", "abc", now)["state"] == "OBSERVED"
    assert monitor.recheck("", row, "main", "new", now)["state"] == "NOT_VERIFIED"
