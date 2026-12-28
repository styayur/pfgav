"""Bounded public Actions observations for the existing portfolio audit."""
from datetime import datetime, timezone
from schedule_health import evaluate
from operations import dimensions
from maintenance import sample
import json
import re
from pathlib import Path
import sys
from urllib.parse import quote
from http.client import HTTPSConnection

from autonomy import classify_issue, review_policy, summarize
from special_sources import observe
from audit_portfolio import gh_json, public_repository, is_error


def classify(w, runs, head, source, now, inactive=False):
    history = sorted((r for r in runs if r["workflow_id"] == w["id"]),
                     key=lambda r: (r["created_at"], r.get("id", 0)), reverse=True)
    last = history[0] if history else {}
    result = last.get("conclusion") or last.get("status")
    def latest(key, value):
        return next((r["created_at"] for r in history if r.get(key) == value), None)

    scheduled = latest("event", "schedule")
    issues = []
    if w["state"] != "active":
        issues.append(w["state"])
    next_due = None
    identity = (w["name"] + " " + w["path"]).lower()
    required = bool(source.get("push") or w["path"].startswith("dynamic/github-code-scanning"))
    retired = source.get("status") == "ABSENT" and source.get("commit_sha") == head and bool(head)
    if retired and not inactive:
        inactive = True
        source = dict(source, inactive="RETIRED")
    if inactive:
        expectation = source.get("inactive", "ARCHIVED")
    elif source.get("intentional") and w["state"] != "active":
        expectation = "INTENTIONALLY_DISABLED"
    elif source.get("scheduled"):
        expectation = "SCHEDULED_SYNC" if "sync" in identity else "SCHEDULED_GOVERNANCE"
        try:
            warnings, next_due = evaluate(source.get("schedule", []), history, now, registered=w.get("created_at"))
            issues.extend(warnings)
        except (KeyError, ValueError, TypeError, AttributeError, OverflowError):
            issues.append("UNKNOWN_SCHEDULE")
    elif required:
        expectation = "REQUIRED_SECURITY" if any(k in identity for k in ("codeql","security","scan")) else "REQUIRED_CI"
    elif source.get("events") and set(source["events"]) <= {
        "pull_request", "pull_request_target", "pull_request_review", "merge_group",
        "workflow_call", "issue_comment", "issues", "workflow_run",
    } and w["state"] == "active" and not history:
        expectation = "EVENT_DRIVEN"
    elif "release" in identity:
        expectation = "ON_DEMAND_RELEASE"
    elif "deploy" in identity:
        expectation = "ON_DEMAND_DEPLOYMENT"
    else:
        expectation = "OPTIONAL"
    matching = []
    if required and not inactive:
        # A successful dispatch at the same SHA does not satisfy a natural push.
        expected = {"push"} if source.get("push") else {"dynamic"}
        matching = [r for r in history if r["head_sha"] == head and r["event"] in expected]
        if not head or not matching:
            issues.append("head_push_not_observed")
        elif matching[0].get("conclusion") != "success":
            issues.append("head_not_successful")
    # Retain the older receipt but never assign a previous push failure to a new head.
    stale = (required and not matching and head and last.get("head_sha") != head
             and last.get("event") == "push" and result in {"failure", "timed_out", "startup_failure", "cancelled"})
    if stale:
        result = None
        issues.append("prior_push_failure")
    if source.get("status") == "ABSENT":
        issues.append("definition_absent")
    if source.get("_error"):
        issues.append("definition_unavailable")
    if source.get("schedule") and not scheduled and "schedule_overdue" in issues:
        issues.append("schedule_not_observed")
    failures = []
    failed_runs = []
    if w["path"] == "dynamic/dependabot/dependabot-updates":
        seen = set()
        for run in history:
            # Update IDs and dependency lists vary across runs of the same directory.
            key = re.split(r" for | - Update", run["name"], maxsplit=1)[0].replace("/.", "/")
            if key not in seen and run["conclusion"] == "failure":
                failures.append(run["html_url"])
                failed_runs.append(run)
            seen.add(key)
        if failures:
            issues.append("dependabot_directory_failure")
    status = "NO_EVIDENCE"
    if inactive or expectation in ("INTENTIONALLY_DISABLED", "EVENT_DRIVEN"):
        status = "NOT_APPLICABLE"
    elif result in ("failure", "timed_out", "startup_failure") or (result == "cancelled" and required):
        status = "FAILED"
    elif result in ("action_required", "waiting"):
        status = "BLOCKED_MANUAL"
    elif issues:
        status = "DEGRADED"
    elif result == "success":
        status = "HEALTHY"
    kind = next((k for k in ("dependabot", "deploy", "release", "security", "codeql", "sync", "audit", "merge")
                 if k in (w["name"] + w["path"]).lower()), "other")
    return dict(head_event_run=matching[0].get("id") if matching else None, expectation=expectation, next_due=next_due, kind=kind, id=w["id"], name=w["name"], path=w["path"], state=w["state"],
                failed_update_ids=[r["id"] for r in failed_runs if r.get("id")],
                current_update_failure=any(r.get("head_sha") in (None, head) for r in failed_runs),
                head_failed=bool(matching and matching[0].get("conclusion") in ("failure", "timed_out", "startup_failure", "cancelled")),
                schedule_outcome=next((r.get("conclusion") for r in history if r["event"] == "schedule"), None),
                schedule_id=next((r.get("id") for r in history if r["event"] == "schedule"), None),
                status=status, failed_updates=failures, outcome=result, signals=issues, sha=last.get("head_sha"),
                event=last.get("event"), observed=last.get("created_at"),
                success=latest("conclusion", "success"), failure=latest("conclusion", "failure"),
                schedule=scheduled, url=last.get("html_url") or w.get("html_url"),
                run_id=last.get("id"), owner="styayur",
                candidate=status in ("DEGRADED", "FAILED"))


def pages_version(name, authorized):
    # No tokens, no external hosts and no redirect following.
    conn = HTTPSConnection("styayur.github.io", timeout=8)
    try:
        path = "/" if name == "styayur.github.io" else "/" + quote(name, safe="") + "/"
        conn.request("GET", path)
        response = conn.getresponse()
        if response.status != 200:
            return "unreachable"
        html = response.read(1_000_000).decode("utf-8", errors="replace")
        matches = re.findall(r'<meta name="git-commit" content="([a-f0-9]{40})"', html)
        if not authorized and not matches and "git-commit" not in html:
            return "not_configured"
        if len(matches) != 1 or not authorized:
            return "unverified"
        return "match" if matches[0] == authorized else "mismatch"
    except OSError:
        return "unreachable"
    finally:
        conn.close()


def problem(row):
    if row["status"] == "NO_EVIDENCE":
        return row["expectation"] not in ("OPTIONAL", "ON_DEMAND_RELEASE", "ON_DEMAND_DEPLOYMENT")
    return row["status"] not in ("HEALTHY", "NOT_APPLICABLE")


def control_status(repo, rules):
    if not isinstance(rules, list) or repo.get("branch_protection") == "unknown":
        return "BLOCKED_PERMISSION"
    if not rules and repo.get("branch_protection") == "absent":
        return "NOT_APPLICABLE"
    if not repo.get("default_branch_sha"):
        return "NO_EVIDENCE"
    tasks = [c for rule in rules if rule.get("type") == "required_status_checks"
             for c in rule.get("parameters", {}).get("required_status_checks", [])]
    if repo.get("branch_protection") == "present":
        if "classic_status_checks" not in repo:
            return "NO_EVIDENCE"
        classic = repo["classic_status_checks"]
        if classic is not None:
            if not isinstance(classic, dict) or not isinstance(classic.get("checks"), list):
                return "NO_EVIDENCE"
            checks = classic["checks"]
            if (not checks or any(not isinstance(c, dict) or not c.get("context") for c in checks)
                    or set(classic.get("contexts", [])) != {c["context"] for c in checks}):
                return "NO_EVIDENCE"
            tasks.extend(dict(context=c["context"], integration_id=c.get("app_id")) for c in checks)
    elif repo.get("branch_protection") != "absent":
        return "NO_EVIDENCE"
    if not tasks:
        return "NOT_APPLICABLE"
    head = repo["default_branch_sha"]
    checks = gh_json([f"repos/{repo['full_name']}/commits/{head}/check-runs?per_page=100"],
                     paginate=True, collection="check_runs")
    if is_error(checks):
        return "BLOCKED_PERMISSION"
    for task in tasks:
        candidates = [c for c in checks["check_runs"] if c.get("name") == task["context"]
                      and c.get("head_sha") == head and c.get("app", {}).get("id") == (task.get("integration_id") or 15368)]
        if not candidates or any(c.get("conclusion") != "success" for c in candidates):
            return "NO_EVIDENCE"
    return "VERIFIED"


def collect(folder):
    inventory = json.loads((folder / "portfolio-inventory.json").read_text())
    raw = json.loads((folder / "raw-github.json").read_text())
    now = datetime.now(timezone.utc)
    rows = []
    samples = []
    sources = {}
    controls = {}
    errors = []
    reviews = {}
    exceptions = json.loads((Path(__file__).resolve().parents[1] / "policy/disabled-workflows.json").read_text())
    pages = {}
    approvals = json.loads((Path(__file__).resolve().parents[1] / "policy/pages-revisions.json").read_text())
    for repo in inventory["repositories"]:
        if not public_repository(repo):
            raise ValueError("Non-public inventory")
        name = repo["full_name"]
        inactive = repo["archived"] or repo["fork"]
        if not inactive and repo["name"] in ("Skimmer-Scraper", "rhizomaybor", "AnamaAura"):
            sources[name] = dict(sha=repo["default_branch_sha"], **observe(repo))
        if not inactive and repo.get("has_pages"):
            pages[name] = pages_version(repo["name"], approvals.get(name))
        branch = quote(repo["default_branch"], safe="")
        base = f"repos/{name}/actions"
        if not inactive and repo.get("empty"):
            controls[name] = "NO_EVIDENCE"
            reviews[name] = "EVIDENCE_PENDING"
        elif not inactive:
            rules = gh_json([f"repos/{name}/rules/branches/{branch}?per_page=100"], paginate=True)
            if is_error(rules):
                if rules.get("_category") == "PERMISSION" and rules.get("_http_status") == 403:
                    repo["restricted_rules"] = True
                else:
                    errors.append("effective_rules")
            reviews[name] = review_policy(repo, rules)
            controls[name] = control_status(repo, rules)
            if repo.get("restricted_rules") and controls[name] == "BLOCKED_PERMISSION":
                controls[name] = "UNKNOWN_RESTRICTED"
            if controls[name] == "BLOCKED_PERMISSION":
                errors.append("checks")
        data = {} if inactive else gh_json([f"{base}/runs?branch={branch}&per_page=100"])
        if is_error(data) or (not inactive and not isinstance(data.get("workflow_runs"), list)):
            errors.append("workflow_runs")
        history = data.get("workflow_runs", [])
        samples.append(sample(history, now))
        current = raw[name]["codeql_runs"].get("workflow_runs", [])
        # Exact-head collection can extend past the default branch window.
        seen = {r["id"] for r in history}
        if not inactive:
            history += [r for r in current if r["id"] not in seen and r.get("event") not in
                        ("pull_request", "pull_request_target")]
        for w in repo["workflows"]:
            source = raw[name]["workflow_sources"].get(w["path"], {})
            source = dict(source, inactive="ARCHIVED" if repo["archived"] else "UPSTREAM_FORK",
                          intentional=w["path"] in exceptions.get(name, []))
            observations = history
            if (not inactive and source.get("scheduled") and len(seen) == 100
                    and not any(r["workflow_id"] == w["id"] and r["event"] == "schedule" for r in history[:100])):
                scheduled = gh_json([f"{base}/workflows/{w['id']}/runs?branch={branch}&event=schedule&per_page=10"])
                if not isinstance(scheduled.get("workflow_runs"), list):
                    errors.append("scheduled_runs")
                observations = history + [r for r in scheduled.get("workflow_runs", [])
                                          if r["id"] not in {x["id"] for x in history}]
            row = classify(w, observations, repo["default_branch_sha"], source, now, inactive)
            row.update(repository=name, category="archived" if repo["archived"] else
                       "fork" if repo["fork"] else "governance" if name.endswith("/portfolio-governance") else "owned")
            row["controls"] = controls.get(name, "NOT_APPLICABLE")
            if row["controls"] == "NO_EVIDENCE" and row["expectation"].startswith("REQUIRED_") and row["status"] == "HEALTHY":
                row["status"] = "DEGRADED"
                row["signals"].append("required_checks_unconfirmed")
            if is_error(data):
                row["signals"].append(data["_category"])
                row["status"] = "BLOCKED_PERMISSION" if data["_category"] == "PERMISSION" else "DEGRADED"
            if row["outcome"] == "success" and w["path"].endswith(("/project-sync.yml", "/portfolio-audit.yml")) and name == "styayur/portfolio-governance":
                artifacts = gh_json([f"{base}/runs/{row['run_id']}/artifacts"])
                if not isinstance(artifacts.get("artifacts"), list):
                    errors.append("artifacts")
                if not any(not a["expired"] for a in artifacts.get("artifacts", [])):
                    row["signals"].append("missing_run_artifact")
                    row["status"] = "DEGRADED"
            row.update(dimensions(row, data["_category"] if is_error(data) else None))
            row["classification"] = classify_issue(row, repo)
            row["candidate"] = row["classification"] == "ACTIVE_FAILURE"
            if row["candidate"]:
                row["remediation_state"] = "DIAGNOSED"
            rows.append(row)
    (folder / "pages-versions.json").write_text(json.dumps(pages, indent=2) + "\n")
    (folder / "special-sources.json").write_text(json.dumps(sources, indent=2) + "\n")
    (folder / "automation-health.json").write_text(json.dumps(rows, indent=2) + "\n")
    result = summarize(inventory, rows, controls, pages, sources, errors, now)
    result["reviews"] = reviews
    if samples:
        result["sample_runs"], result["sample_elapsed_seconds"], result["capped_repositories"] = map(
            sum, zip(*samples))
    (folder / "autonomy.json").write_text(json.dumps(result, indent=2) + "\n")
    problems = [r for r in rows if problem(r)]
    with (folder / "audit-summary.md").open("a", encoding="utf-8") as out:
        print(f"\n## Actions health\n\n{len(rows)} workflows, {len(problems)} need investigation. "
              "Window: last 100 default branch runs per repository. See automation-health.json.", file=out)
    return int(result["governance"] == "BLOCKED")


if __name__ == "__main__":
    sys.exit(collect(Path(sys.argv[1])))
