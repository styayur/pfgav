"""Boundaries for weekly reuse, daily signals and the monthly comparison."""
import json
from datetime import datetime, timezone
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import daily
import incremental
from automation_health import classify
from autonomy import classify_issue
from maintenance import sample, trend

NOW = datetime(2026, 12, 27, 12, tzinfo=timezone.utc)


def test_parser_reuse_does_not_reuse_verdicts(monkeypatch):
    repo = dict(id=1, default_branch="main", default_branch_sha="a"*40,
                files={}, workflows=[dict(id=3, path="ci"), dict(id=4, path="cron")])
    source = dict(events=["push"], push=True, scheduled=False, local_sarif=False, uses_codeql=True,
                  sha="b"*40, verdict="success", raw="never export")
    saved = {"1": incremental.checkpoint(repo, [], {"ci": source, "cron": dict(source, scheduled=True)})}
    restored = incremental.restored_sources(saved, repo, [])
    assert set(restored) == {"ci"} and restored["ci"]["uses_codeql"]
    assert "never export" not in json.dumps(saved) and "verdict" not in restored["ci"]
    assert not incremental.restored_sources(saved, dict(repo, default_branch_sha="e"*40), [])
    assert not incremental.facts(dict(source, events=["arbitrary marker"]))
    monkeypatch.setattr(incremental, "parser_version", lambda: "changed")
    assert not incremental.restored_sources(saved, repo, [])


def test_previous_push_cannot_fail_new_head():
    workflow = dict(id=4, state="active", path="ci.yml", name="CI")
    run = dict(id=1, workflow_id=4, head_sha="old", event="push", conclusion="failure",
               created_at="2026-12-25T01:00:00Z")
    row = classify(workflow, [run], "new", {"push": True}, NOW)
    assert row["run_id"] == 1 and "prior_push_failure" in row["signals"]
    assert classify_issue(row, {}) == "EVIDENCE_PENDING"
    assert classify_issue(classify(workflow, [run], "old", {"push": True}, NOW), {}) == "ACTIVE_FAILURE"


def test_no_daily_write_for_same_state(tmp_path, monkeypatch):
    monkeypatch.setenv("GITHUB_OUTPUT", str(tmp_path / "output"))
    state = {"services": {}, "repositories": {"1": {"pages": "unreachable"}}}
    assert not daily.publish(state, state, tmp_path)
    assert not list(tmp_path.iterdir())
    assert not daily.publish({}, state, tmp_path)
    assert json.loads((tmp_path / "watch.json").read_text()) == state


def test_weekly_window_and_no_recovery_by_removal():
    run = dict(status="completed", run_started_at="2026-12-27T10:00:00Z", updated_at="2026-12-27T10:00:35Z")
    assert sample([run, dict(run, status="in_progress")], NOW) == (1, 35, 0)
    state = dict(faults=[], sample_elapsed_seconds=35)
    rows = [dict(repository_id=1, workflow_id=3, classification="ACTIVE_FAILURE", status="FAILED")]
    old = trend(rows, state, {}, NOW, {}, [])
    assert old["review"]["newly_active"] is None
    assert "review" not in trend(rows, state, {"trend": old}, NOW, {}, [])
    future = trend([], state, {"trend": old}, NOW.replace(year=2027, month=1), {}, [])
    assert future["review"]["unconfirmed"] == ["1/3"] and not future["review"]["recovered"]

def test_watch_keeps_natural_failure_and_detects_control_loss(monkeypatch):
    import base64
    run = dict(workflow_id=9, event="schedule", created_at="2026-12-21T00:00:00Z",
               conclusion="failure", head_sha="old", head_branch="main", id=7,
               path=".github/workflows/x.yml", run_attempt=1)
    latest = dict(run, event="workflow_dispatch", head_sha="main", conclusion="success",
                  created_at="2026-12-27T01:00:00Z", id=8)
    branch = {"commit": {"sha": "main"}, "protected": False}
    payload = {"branches/main": branch, "actions/runs": {"workflow_runs": [latest, run]},
               "actions/workflows/9": dict(id=9, path=".github/workflows/x.yml", state="active",
                                           created_at="2026-12-01T00:00:00Z"),
               "contents/.github/workflows/x.yml": dict(content=base64.b64encode(
                   b'on: {schedule: [{cron: "0 0 * * 1"}]}'))}

    def read(paths, paginate=False):
        key = paths[0].split("repos/styayur/example/")[1].split("?")[0]
        return [] if paginate else payload[key]

    monkeypatch.setattr(daily, "gh_json", read)
    repo = dict(name="example", full_name="styayur/example", has_pages=False, default_branch="main")
    rows = [dict(workflow_id=9, expectation="SCHEDULED_GOVERNANCE")]
    assert daily.signals(repo, rows, NOW, {}) == {
        "branch": "unprotected", "9": ["natural_failure", "scheduled_run_unverified"],
        "schedules": {"9": {"latest": 7, "attempt": 1, "windows": [{
            "due": "2026-12-21T00:00:00+00:00", "deadline": "2026-12-21T06:00:00+00:00",
            "next_slot": "2026-12-28T00:00:00+00:00", "run": 7, "attempt": 1, "outcome": "failure"}]}}}
    branch["protected"] = True
    run["conclusion"] = "success"
    assert daily.signals(repo, rows, NOW, {}) == {}
    missed = daily.signals(repo, rows, NOW.replace(day=29), {})
    assert missed["9"] == ["schedule_overdue"]
    assert missed["schedules"]["9"]["windows"][0]["run"] is None
    assert missed != daily.signals(repo, rows, NOW.replace(year=2027, month=1, day=5), {})
    rows[0]["expectation"] = "REQUIRED_CI"
    assert daily.signals(repo, rows, NOW, {}) == {"9": ["head_unverified", "main", None]}
    payload["actions/runs"]["workflow_runs"].append(dict(latest, event="push", id=6, conclusion="failure"))
    assert daily.signals(repo, rows, NOW, {}) == {"9": ["head_unverified", "main", "failure"]}
    latest["conclusion"] = "failure"
    first = daily.signals(repo, rows, NOW, {})
    latest["id"] += 1
    assert first and daily.signals(repo, rows, NOW, {}) == first
    branch["commit"]["sha"] = latest["head_sha"] = "next"
    assert daily.signals(repo, rows, NOW, {}) != first


def test_required_run_matches_default_head_event_and_workflow():
    codeql = dict(workflow_id=1, event="dynamic", path="dynamic/github-code-scanning/codeql",
                  head_sha="abcd", head_branch="main", id=4, created_at="2026-12-27T01:00:00Z")
    candidates = [codeql, dict(codeql, event="push"), dict(codeql, event="workflow_dispatch"),
                  dict(codeql, path=".github/workflows/manual.yml"), dict(codeql, head_branch="feature"),
                  dict(codeql, workflow_id=2), dict(codeql, head_sha="another")]
    assert daily.required_runs(candidates, 1, "main", "abcd") == [codeql]


def test_repeat_patch_not_announced_for_unrelated_drift(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("GITHUB_OUTPUT", str(tmp_path / "output"))
    old = {"repositories": {"1": {"fixes": {"patch_available": 1}}}, "services": {}}
    new = {"repositories": {"1": dict(old["repositories"]["1"], branch="unprotected")}, "services": {}}
    daily.publish(old, new, tmp_path)
    assert "Patched dependency" not in capsys.readouterr().out
