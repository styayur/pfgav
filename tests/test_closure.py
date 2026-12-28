from pathlib import Path
import subprocess
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import controlled_repair as repair
from closure import dimensions, fixes, schedule_runs


def test_upstream_change_and_deduplication():
    alert = {"security_vulnerability": {"package": {"name": "example", "ecosystem": "pip"},
                                        "vulnerable_version_range": "<2", "first_patched_version": None},
             "security_advisory": {"ghsa_id": "example"}}
    before = fixes([alert, alert])
    assert before["upstream"] == 1
    alert["security_vulnerability"]["first_patched_version"] = {"identifier": "2.0"}
    after = fixes([alert])
    assert after["patch_available"] == 1 and before["digest"] != after["digest"]
    assert "example" not in str(after)


def test_schedule_uses_only_complete_pages():
    run = dict(workflow_id=1, event="schedule")
    history = [run, dict(workflow_id=2, event="schedule"), dict(workflow_id=1, event="workflow_dispatch")]
    assert schedule_runs(history, 1, lambda: pytest.fail()) == [run]
    assert schedule_runs([run] * 100, 1, lambda: {"workflow_runs": []}) == []


def test_pending_scheduler_does_not_override_service_or_supply_chain():
    rows = [dict(expectation="SCHEDULED_SYNC", signals=[], classification="EVIDENCE_PENDING",
                 schedule_outcome=None, schedule_id=None, controls="NO_EVIDENCE")]
    inventory = [dict(review="UNKNOWN_RESTRICTED", alerts={"dependabot_alerts": 4})]
    summary = dict(governance="OPERATIONAL", portfolio_health="DEGRADED", pr_flags={},
                   external_dependencies="PENDING")
    result = dimensions(rows, inventory, summary)
    assert result["GOVERNANCE_STATUS"] == "OPERATIONAL"
    assert result["SUPPLY_CHAIN_STATUS"] == "OPEN_ALERTS"
    assert result["SCHEDULER_STATUS"] == "WAITING_NATURAL"
    assert result["PLATFORM_COVERAGE"] == "RESTRICTED"
    rows[0].update(signals=["schedule_overdue"], classification="ACTIVE_FAILURE")
    assert dimensions(rows, inventory, summary)["SCHEDULER_STATUS"] == "FAILED_OR_OVERDUE"


def test_exact_recipe(monkeypatch):
    monkeypatch.setitem(repair.RECIPES, "test", (repair.blob(b"doc\r\n"), "approved", "guide"))
    assert repair.plan("test", b"doc\r\n", "approved") == b"doc\r\n\r\nguide\r\n"
    for content, policy in [(b"changed", "approved"), (b"doc\r\n", "other"), (b"guide\n", "approved")]:
        with pytest.raises(repair.Stop):
            repair.plan("test", content, policy)


@pytest.mark.parametrize("fault", ["stale", "wrong_app", "failed", "skipped", "truncated", "draft", "dirty"])
def test_native_gate(fault):
    pr = dict(head={"sha": "H"}, base={"sha": "B"}, state="open", draft=False,
              mergeable=True, mergeable_state="clean")
    check = dict(head_sha="H", conclusion="success", name="ci", app={"id": 1}, status="completed")
    checks = dict(total_count=1, check_runs=[check])
    repair.ready(pr, "H", "B", checks, {("ci", 1)})
    if fault == "stale":
        pr["head"]["sha"] = "other"
    elif fault == "wrong_app":
        check["app"]["id"] = 2
    elif fault == "truncated":
        checks["total_count"] = 2
    elif fault == "draft":
        pr["draft"] = True
    elif fault == "dirty":
        pr["mergeable_state"] = "dirty"
    else:
        check["conclusion"] = fault
    with pytest.raises(repair.Stop):
        repair.ready(pr, "H", "B", checks, {("ci", 1)})


def test_transient_reads_and_uncertain_write(monkeypatch):
    waits = []
    monkeypatch.setattr(repair.time, "sleep", waits.append)

    def timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired("gh", 35)

    monkeypatch.setattr(repair.subprocess, "run", timeout)
    with pytest.raises(repair.Stop, match="READ_UNAVAILABLE"):
        repair.api("path")
    assert waits == [1, 2]
    with pytest.raises(repair.Stop, match="WRITE_UNCONFIRMED"):
        repair.api("path", "POST")
    assert waits == [1, 2]
