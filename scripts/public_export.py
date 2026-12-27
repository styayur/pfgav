"""Export only typed, reviewed values from the runner's private workspace."""
import json
import os
from pathlib import Path
from audit_portfolio import DOCUMENT_PATHS
from autonomy import CLASSES, SERVICES
from incremental import checkpoint
from maintenance import trend
import sys
from datetime import datetime, timezone
from operations import ledger, RUNTIME, EVIDENCE, REMEDIATION, AUTONOMY, POLICY

STATES = {"HEALTHY", "RECOVERED", "FAILED", "NO_EVIDENCE", "DEGRADED", "BLOCKED_MANUAL",
          "BLOCKED_PERMISSION", "BLOCKED_UPSTREAM", "NOT_APPLICABLE"}
PERMISSIONS = ("administration", "security_events", "secret_scanning_alerts",
               "vulnerability_alerts", "discussions", "metadata", "contents", "issues",
               "actions", "checks", "pull_requests")
ALERTS = ("secret_scanning_alerts", "dependabot_alerts", "code_scanning_alerts")


def count(value):
    return value if type(value) is int and value >= 0 else None


def enum(value, choices):
    return value if isinstance(value, str) and value in choices else "UNKNOWN"


LAYERS = ("registration_permissions", "granted_permissions", "requested_permissions")


def denial_counts(errors, evidence):
    frozen = evidence.get("authentication") == "GITHUB_APP_INSTALLATION" and all(
        evidence.get(field, {}).get("metadata") == "read"
        and evidence[field].get("secret_scanning_alerts", "none") == "none" for field in LAYERS)
    denials = [x for x in errors if x.get("error_category") == "PERMISSION"]
    expected = sum(frozen and x.get("endpoint") == "secret_scanning" for x in denials)
    return dict(denied=len(denials), policy_frozen=expected,
                unexpected_denials=len(denials) - expected)


def export(root):
    def load(file, default):
        path = root / file
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default

    data = load("portfolio-inventory.json", {})
    meta = data.get("meta", {})
    repos = data.get("repositories", [])
    status = enum(meta.get("status"), {"COMPLETE", "PARTIAL", "FAILED"})
    ids = {}
    inventory = []
    state = load("autonomy.json", {})
    cache = {}
    prior = load("prior.json", {})
    previous = {(r["repository_id"], r["workflow_id"]): r for r in prior.get("rows", [])}
    for r in repos:
        if r.get("private") is not False or r.get("visibility") != "PUBLIC":
            raise ValueError("Unsafe inventory")
        rid = count(r["id"])
        if not rid or r["full_name"] in ids or rid in ids.values():
            raise ValueError("Invalid inventory")
        ids[r["full_name"]] = rid
        alerts = {key: count(r[key].get("count")) if r[key].get("status") == "OK" else None
                  for key in ALERTS if isinstance(r.get(key), dict)}
        coverage = r.get("codeql_coverage", {})
        if r.get("default_branch_sha") and "files" in r:
            cache[str(rid)] = checkpoint(r, DOCUMENT_PATHS, {**r["api_status"], **r.get("workflow_facts", {})})
        review = state.get("reviews", {}).get(r["full_name"], "NOT_APPLICABLE")
        inventory.append(dict(repository_id=rid, alerts=alerts, empty=r.get("empty") is True,
                              external="EXTERNAL_BLOCKER" if r.get("upstream_pending") is True else None,
                              review=enum(review, CLASSES | {"NATIVE_REVIEW_REQUIRED"}),
                              reused_files=count(r.get("reused_files")) or 0,
                              reused_definitions=count(r.get("reused_definitions")) or 0,
                              file_observations=count(r.get("file_observations")) or 0,
                              secret_frozen=r.get("secret_scanning_alerts", {}).get("status") == "POLICY_FROZEN",
                              coverage=enum(coverage.get("status"), {
                                  "SUCCESS", "FAILED", "MISSING", "PENDING", "DISABLED",
                                  "PERMISSION", "ERROR", "NOT_APPLICABLE"}),
                              language_coverage=enum(coverage.get("language_coverage", {}).get("status"),
                                                     {"COMPLETE", "PARTIAL", "MISSING", "NOT_APPLICABLE"}),
                              current_analyses=count(r.get("codeql_coverage", {}).get("current_analysis_count"))))
    if not repos or meta.get("repo_count") != len(repos) or not isinstance(meta.get("errors"), list):
        status = "FAILED"
    elif (status == "COMPLETE") != (not meta["errors"]):
        status = "FAILED"
    evidence = load("app-permissions.json", {})
    counts = denial_counts(meta.get("errors", []), evidence)
    rows = []
    for row in load("automation-health.json", []):
        rid = ids[row["repository"]]
        previous_row = previous.get((rid, row["id"]), {})
        rows.append(dict(repository_id=rid, workflow_id=count(row["id"]), run_id=count(row.get("run_id")),
                         classification=enum(row["classification"], CLASSES) if row.get("classification") else None,
                         schedule_id=count(row.get("schedule_id")),
                         schedule_outcome=enum(row.get("schedule_outcome"), {"success", "failure", "cancelled",
                             "skipped", "action_required", "timed_out", "startup_failure", "neutral"})
                             if row.get("schedule_id") else None,
                         failed_update_ids=[count(i) for i in row.get("failed_update_ids", [])],
                         signals=[enum(s, {"definition_unavailable", "definition_absent", "schedule_not_observed",
                             "dependabot_directory_failure", "scheduled_run_unverified", "UNKNOWN_SCHEDULE",
                             "schedule_overdue", "prior_push_failure", "head_push_not_observed", "head_not_successful",
                             "required_checks_unconfirmed", "missing_run_artifact", "disabled_manually",
                             "disabled_inactivity", "disabled_fork"}) for s in row.get("signals", [])],
                         runtime_health=enum(row.get("runtime_health"), RUNTIME),
                         governance_evidence=enum(row.get("governance_evidence"), EVIDENCE),
                         remediation_state=enum(row.get("remediation_state"), REMEDIATION),
                         autonomy_state=enum(row.get("autonomy_state"), AUTONOMY),
                         status=enum(row["status"], STATES),
                         controls=enum(row["controls"], STATES | {"VERIFIED", "UNKNOWN_RESTRICTED"}),
                         expectation=enum(row["expectation"], {"REQUIRED_CI", "REQUIRED_SECURITY",
                             "SCHEDULED_GOVERNANCE", "SCHEDULED_SYNC", "ON_DEMAND_DEPLOYMENT",
                             "ON_DEMAND_RELEASE", "OPTIONAL", "INTENTIONALLY_DISABLED", "RETIRED", "EVENT_DRIVEN", "ARCHIVED", "UPSTREAM_FORK"})))
        current = rows[-1]
        changed = any(current[k] != previous_row.get(k) for k in current)
        current["delta"] = "NEW" if not previous_row else "UNCHANGED" if not changed else "CHANGED"
        if (changed and previous_row.get("classification") in {"ACTIVE_FAILURE", "EVIDENCE_PENDING"}
                and current["status"] == "HEALTHY" and current["controls"] in {"VERIFIED", "NOT_APPLICABLE"}
                and current["runtime_health"] == "HEALTHY" and current["run_id"]
                and current["run_id"] != previous_row.get("run_id")):
            current["delta"] = "REVERIFIED"
    app = evidence.get("granted_permissions", {})
    perms = {k: enum(app.get(k, "none"), {"read", "write", "none"}) if app else "UNKNOWN" for k in PERMISSIONS}
    sources = [{"repository_id": ids[k], "status": enum(v.get("status"), {"verified", "unverified"})}
               for k, v in load("special-sources.json", {}).items()]
    pages = [{"repository_id": ids[k], "status": enum(v, {"unreachable","match","mismatch","unverified","not_configured"})}
             for k, v in load("pages-versions.json", {}).items()]
    flags = load("pr-flags.json", {})
    result = dict(governance=enum(state.get("governance"), {"VERIFYING", "OPERATIONAL", "BLOCKED"}),
                  audit_coverage=enum(state.get("audit_coverage"), {"COMPLETE", "PARTIAL"}),
                  portfolio_health=enum(state.get("portfolio_health"), {"HEALTHY", "DEGRADED"}),
                  external_dependencies=enum(state.get("external_dependencies"), {"PENDING", "RESOLVED"}),
                  pr_flags={k: count(flags.get(k, 0)) for k in
                            ("HEAD_CHANGED", "JUSTIFY", "MANDATORY_REVIEW", "UNAVAILABLE", "UNTRACKED", "DOCUMENTED")},
                  run_id=int(os.environ.get("GITHUB_RUN_ID", "0")), prior_run=count(prior.get("run")),
                  reused_files=sum(r["reused_files"] for r in inventory),
                  reused_definitions=sum(r["reused_definitions"] for r in inventory),
                  file_observations=sum(r["file_observations"] for r in inventory),
                  collection_errors=count(state.get("collection_errors")),
                  faults=[enum(f, set(SERVICES) | {"CENTRAL_CONTROLS"}) for f in state.get("faults", [])],
                  repository_classes={k: sum(k in (r["external"], r["review"]) for r in inventory)
                                      for k in ("EXTERNAL_BLOCKER", "ACCEPTED_EXCEPTION", "UNKNOWN_RESTRICTED")},
                  workflow_classes={k: sum(r["classification"] == k for r in rows) for k in sorted(CLASSES)},
                  changes={k: sum(r["delta"] == k for r in rows) for k in ("NEW", "CHANGED", "UNCHANGED", "REVERIFIED")})
    if result["governance"] in {"VERIFYING", "OPERATIONAL"} and (
            status != "COMPLETE" or result["audit_coverage"] != "COMPLETE" or result["faults"]
            or result["collection_errors"] != 0 or not rows):
        raise ValueError("Inconsistent governance verdict")
    # Raw HEADs, the incident journal and the previous snapshot stay runner-local.
    heads = {r["id"]: r.get("default_branch_sha") for r in repos}
    incidents = ledger(rows, heads, datetime.now(timezone.utc).isoformat(), load("incidents.json", {}))
    (root / "incidents.json").write_text(json.dumps(incidents, indent=2))
    output = root / "publish"
    output.mkdir()
    summary = trend(rows, dict(state, faults=result["faults"]), prior, datetime.now(timezone.utc),
                    result["pr_flags"], inventory)
    for filename, payload in [
        ("maintenance", summary),
        ("portfolio-inventory", dict(schema=2, status=status, repositories=inventory, **counts)),
        ("audit-scope", dict(selection=enum(evidence.get("selection"), {"all", "selected"}),
                             reads={key: [enum(evidence[field].get(key, "none"), {"read", "write", "none"})
                                          if evidence.get(field) else "UNKNOWN" for field in LAYERS]
                                    for key in PERMISSIONS[:4]})),
        ("checkpoint", cache), ("autonomy", result), ("automation-health", rows), ("app-permissions", perms),
        ("special-sources", sources), ("pages-versions", pages)
    ]:
        (output / (filename + ".json")).write_text(json.dumps(payload, indent=2) + "\n")
    (output / "audit-summary.md").write_text(
        f"## Portfolio audit {status}\n\nPublic repositories {len(repos)}. "
        f"Denied reads {counts['denied']}. Denied under freeze {counts['policy_frozen']}. Unexpected {counts['unexpected_denials']}. "
        f"Frozen reads omitted {sum(r.get('secret_scanning_alerts', {}).get('status') == 'POLICY_FROZEN' for r in repos)}. "
        f"Workflow observations {len(rows)}. See sanitized JSON for results.\n\n"
        f"Governance {result['governance']}, coverage {result['audit_coverage']}, "
        f"portfolio {result['portfolio_health']}, external dependencies {result['external_dependencies']}. "
        f"Reused file observations {result['reused_files']}. Validate the completed run before acceptance.\n\n"
        f"PR follow-up counts: {result['pr_flags']}\n")
    if "review" in summary:
        with (output / "audit-summary.md").open("a") as out:
            print("\nMonthly review in maintenance.json. Seven-day default branch sample, "
                  "up to 100 runs per repository. Elapsed seconds exclude billing adjustments.", file=out)
    if sum(f.stat().st_size for f in output.iterdir()) > POLICY["audit_artifact_bytes"]:
        raise ValueError("Audit export budget exceeded")
    return int(status in ("UNKNOWN", "FAILED") or not rows)


if __name__ == "__main__":
    try:
        sys.exit(export(Path(sys.argv[1])))
    except Exception:
        sys.exit("Public export rejected")
