"""Independent audit and product dispositions. Never dispatch or authorize a merge."""
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path
import json
import os
import re

from incremental import CENTRAL

ROOT = Path(__file__).resolve().parents[1]
POLICY = json.loads((ROOT / "policy/repository-lifecycle.json").read_text())["sharedGovernance"]
HISTORY = json.loads((ROOT / "policy/reviewed-update-failures.json").read_text())
CLASSES = set("""ACTIVE_FAILURE HISTORICAL_FAILURE EVIDENCE_PENDING EXTERNAL_BLOCKER
UNKNOWN_RESTRICTED ACCEPTED_EXCEPTION NOT_APPLICABLE""".split())
SERVICES = {"portfolio-audit.yml": 192, "project-sync.yml": 48, "assurance-watchdog.yml": 48,
            "self-governance.yml": None}
FAILURES = {"failure", "timed_out", "startup_failure", "cancelled", "action_required"}


def review_policy(repo, rules):
    """Waive only the second person. Never override a live native rule."""
    if repo.get("restricted_rules") or not isinstance(rules, list) or repo["branch_protection"] == "unknown":
        return "UNKNOWN_RESTRICTED" if repo.get("restricted_rules") else "EVIDENCE_PENDING"
    if (not POLICY["individualMaintenance"]["waiveSecondReviewer"]
            or not repo["full_name"].startswith("styayur/") or repo["fork"] or repo["archived"]):
        return "NOT_APPLICABLE"
    requirements = [r.get("parameters", {}) for r in rules if r.get("type") == "pull_request"]
    if repo.get("classic_reviews") is not None:
        requirements.append(repo["classic_reviews"])
    for rule in requirements:
        if (rule.get("required_approving_review_count") != 0 or rule.get("require_code_owner_review")
                or rule.get("require_last_push_approval") or rule.get("required_reviewers")):
            return "NATIVE_REVIEW_REQUIRED"
    return "ACCEPTED_EXCEPTION"


def classify_issue(row, repo):
    if row["status"] == "NOT_APPLICABLE":
        return "NOT_APPLICABLE"
    if row["kind"] == "dependabot" and row["failed_updates"]:
        reviewed = {str(i) for i in HISTORY.get(repo["full_name"], [])}
        ids = {str(i) for i in row["failed_update_ids"]}
        # Only individually reviewed old attempts. A new failure or a failed
        # directory at the current revision always reopens the incident.
        if (ids and len(ids) == len(row["failed_updates"]) and ids <= reviewed
                and not row["current_update_failure"] and repo["dependabot_alerts"].get("count") == 0
                and set(row["signals"]) <= {"dependabot_directory_failure"}
                and row["outcome"] in {"failure", "success"}):
            return "HISTORICAL_FAILURE"
        return "ACTIVE_FAILURE"
    if (row.get("repository") == CENTRAL and row.get("path", "").split("/")[-1] in SERVICES
            and set(row["signals"]) & {"schedule_overdue", "scheduled_run_unverified"}
            and row["outcome"] in {"success", "in_progress"} and row.get("schedule")
            and row["schedule"] < row["observed"] and row.get("schedule_outcome") in FAILURES
            and set(row["signals"]) <= {"schedule_overdue", "scheduled_run_unverified", "schedule_not_observed"}):
        # Keep the failed slot explicit. Service liveness has a separate clock.
        return "HISTORICAL_FAILURE" if row["outcome"] == "success" else "EVIDENCE_PENDING"
    if row["outcome"] in FAILURES or row.get("head_failed") or "scheduled_run_unverified" in row["signals"]:
        return "ACTIVE_FAILURE"
    if row.get("controls") == "UNKNOWN_RESTRICTED" and row["status"] == "HEALTHY":
        return "UNKNOWN_RESTRICTED"
    if row["status"] == "HEALTHY":
        return None
    if row["status"] == "BLOCKED_PERMISSION" and repo.get("restricted_rules"):
        return "UNKNOWN_RESTRICTED"
    if "schedule_overdue" in row["signals"]:
        return "ACTIVE_FAILURE"
    return "EVIDENCE_PENDING"


def summarize(inventory, rows, controls, pages, sources, collection_errors, now):
    repos = inventory["repositories"]
    owned = [r for r in repos if not r["archived"] and not r["fork"]]
    expected = {(r["full_name"], w["id"]) for r in repos for w in r["workflows"]}
    actual = {(r["repository"], r["id"]) for r in rows}
    complete = (inventory["meta"]["status"] == "COMPLETE" and not inventory["meta"]["errors"]
                and len(repos) == inventory["meta"]["repo_count"] and bool(rows)
                and len(rows) == len(actual) and actual == expected and not collection_errors
                and set(controls) == {r["full_name"] for r in owned}
                and set(pages) == {r["full_name"] for r in owned if r.get("has_pages")}
                and len(sources) == 3)
    core = {r["path"].split("/")[-1]: r for r in rows if r["repository"] == CENTRAL
            and r["path"].startswith(".github/workflows/")}
    faults = []
    central = next((r for r in owned if r["full_name"] == CENTRAL), None)
    if (not central or central["codeql_coverage"]["status"] != "SUCCESS"
            or controls.get(CENTRAL) != "VERIFIED" or central.get("restricted_rules")
            or central["dependabot_alerts"].get("count") != 0 or central["code_scanning_alerts"].get("count") != 0):
        faults.append("CENTRAL_CONTROLS")
    observing_self = False
    for path, hours in SERVICES.items():
        row = core.get(path)
        if (not row or row["state"] != "active" or "definition_absent" in row["signals"]
                or "UNKNOWN_SCHEDULE" in row["signals"] or (hours and not row["next_due"])
                or (hours and (not row.get("schedule") or not timedelta(0) <= now - datetime.fromisoformat(
                    row["schedule"].replace("Z", "+00:00")) <= timedelta(hours=hours)))):
            faults.append(path)
            continue
        # This run can only be accepted after GitHub completes it and stores
        # the artifact. An in-flight audit must never certify itself.
        if (path == "portfolio-audit.yml" and os.getenv("GITHUB_RUN_ID")
                and str(row["run_id"]) != os.environ["GITHUB_RUN_ID"]):
            faults.append(path)
            continue
        if (path == "portfolio-audit.yml" and os.getenv("GITHUB_RUN_ID")
                and str(row["run_id"]) == os.environ["GITHUB_RUN_ID"]
                and central and row["outcome"] == "in_progress" and row["sha"] == central["default_branch_sha"]):
            observing_self = True
            continue
        stale = hours and (not row["observed"] or not timedelta(0) <= now - datetime.fromisoformat(
            row["observed"].replace("Z", "+00:00")) <= timedelta(hours=hours))
        if (stale or row["outcome"] != "success" or not row["run_id"]
                or set(row["signals"]) - {"schedule_overdue", "scheduled_run_unverified"}
                or not central or (not hours and row["sha"] != central["default_branch_sha"])):
            faults.append(path)
    degraded = (not complete or any(
        r["classification"] == "ACTIVE_FAILURE" or
        (r["classification"] == "EVIDENCE_PENDING" and r["expectation"] not in
         {"OPTIONAL", "ON_DEMAND_RELEASE", "ON_DEMAND_DEPLOYMENT"})
        for r in rows if r["category"] == "owned")
        or any(v not in {"match", "not_configured"} for v in pages.values())
        or any(v["status"] != "verified" for v in sources.values())
        or any(controls.get(r["full_name"]) not in {"VERIFIED", "NOT_APPLICABLE"}
               or r["codeql_coverage"]["status"] != "SUCCESS"
               or any(r[k].get("count") != 0 for k in ("code_scanning_alerts", "dependabot_alerts"))
               for r in owned if r["full_name"] != CENTRAL))
    return dict(governance="BLOCKED" if faults or not complete else "VERIFYING" if observing_self else "OPERATIONAL",
                audit_coverage="COMPLETE" if complete else "PARTIAL",
                portfolio_health="DEGRADED" if degraded else "HEALTHY",
                external_dependencies="PENDING" if any(r.get("upstream_pending") for r in owned) else "RESOLVED",
                faults=faults, collection_errors=len(collection_errors),
                class_counts=dict(Counter(r["classification"] for r in rows if r["classification"])))


def finalize(receipt, result, current_sha, artifact):
    """Accept the exact completed main receipt, never a PR or a stale success."""
    if (result.get("governance") not in {"VERIFYING", "OPERATIONAL"} or result.get("faults") != []
            or result.get("audit_coverage") != "COMPLETE" or result.get("collection_errors") != 0
            or result.get("portfolio_health") not in {"HEALTHY", "DEGRADED"}
            or result.get("external_dependencies") not in {"RESOLVED", "PENDING"}
            or not re.fullmatch("[0-9a-f]{40}", current_sha)
            or receipt.get("head_sha") != current_sha or receipt.get("head_branch") != "main"
            or receipt.get("head_repository", {}).get("full_name") != CENTRAL
            or receipt.get("path") != ".github/workflows/portfolio-audit.yml"
            or receipt.get("event") not in {"schedule", "workflow_dispatch"}
            or receipt.get("status") != "completed" or receipt.get("conclusion") != "success"
            or not receipt.get("id") or result.get("run_id") != receipt["id"]
            or not receipt.get("run_attempt") or artifact.get("expired") is not False
            or artifact.get("name") != f"portfolio-audit-{receipt['id']}-{receipt['run_attempt']}"
            or artifact.get("size_in_bytes", 0) <= 0):
        raise ValueError("No matching completed main audit")
    return dict(result, governance="OPERATIONAL")
