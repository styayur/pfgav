"""Derive separate receipt dimensions without changing native gates."""
from collections import Counter
import hashlib
import json


def fixes(alerts):
    # No package names, file paths or free text in the public watchdog.
    groups = {}
    for alert in alerts:
        vuln = alert["security_vulnerability"]
        key = (alert["security_advisory"]["ghsa_id"], vuln["package"]["ecosystem"],
               vuln["package"]["name"], vuln["vulnerable_version_range"])
        patched = (vuln.get("first_patched_version") or {}).get("identifier")
        groups.setdefault(key, set()).add(patched)
    counts = Counter()
    for versions in groups.values():
        counts["conflict" if len(versions) != 1 else
               "upstream" if None in versions else "patch_available"] += 1
    fingerprint = sorted((key, sorted(str(v) for v in values)) for key, values in groups.items())
    return dict(counts, digest=hashlib.sha256(json.dumps(fingerprint).encode()).hexdigest())


def schedule_runs(history, workflow, fetch):
    # Only reuse a complete branch page. A truncated page cannot prove absence.
    if len(history) < 100:
        return [r for r in history if r["workflow_id"] == workflow and r["event"] == "schedule"]
    return fetch()["workflow_runs"]


def dimensions(rows, inventory, summary):
    active = [r for r in rows if r["classification"] == "ACTIVE_FAILURE"]
    pending = [r for r in rows if r["classification"] == "EVIDENCE_PENDING"]
    scheduled = [r for r in rows if r["expectation"].startswith("SCHEDULED_")]
    late = [r for r in scheduled if any("schedule" in s.lower() for s in r["signals"])
            or r["schedule_outcome"] not in (None, "success")]
    waiting = [r for r in scheduled if not r["schedule_id"] or r["schedule_outcome"] is None]
    controls = Counter(r["controls"] for r in rows if r["classification"] != "NOT_APPLICABLE")
    gaps = sum(v for k, v in controls.items() if k not in ("VERIFIED", "NOT_APPLICABLE"))
    alerts = [r["alerts"]["dependabot_alerts"] for r in inventory]
    restricted = sum(r["review"] == "UNKNOWN_RESTRICTED" for r in inventory)
    return {
        "REMEDIATION_STATUS": "ACTIVE_FAILURE" if active else "EVIDENCE_PENDING" if pending else
                              "OWNER_DECISION" if summary["pr_flags"].get("MANDATORY_REVIEW") else
                              "EXTERNAL_PENDING" if summary["external_dependencies"] != "RESOLVED" else "COMPLETE",
        "GOVERNANCE_STATUS": summary["governance"],
        "COMPLIANCE_STATUS": "CONTROL_GAPS" if gaps else "OBSERVED_CONTROLS_VERIFIED" if controls.get("VERIFIED")
                             else "UNVERIFIED",
        "PORTFOLIO_HEALTH": summary["portfolio_health"],
        "SUPPLY_CHAIN_STATUS": "OPEN_ALERTS" if any(alerts) else "UNVERIFIED" if not alerts or None in alerts
                               else "NO_OBSERVED_ALERTS",
        "SCHEDULER_STATUS": "FAILED_OR_OVERDUE" if late else "WAITING_NATURAL" if waiting else
                            "VERIFIED" if scheduled else "UNVERIFIED",
        "PLATFORM_COVERAGE": "RESTRICTED" if restricted else "PUBLIC_SCOPE_ONLY",
        "evidence": dict(active=len(active), pending=len(pending), controls=dict(controls),
                         scheduled=len(scheduled), missing_receipts=len(waiting), schedule_exceptions=len(late),
                         open_alerts=sum(v for v in alerts if v is not None), missing_alert_reads=alerts.count(None),
                         restricted=restricted, owner_review=summary["pr_flags"].get("MANDATORY_REVIEW"))
    }
