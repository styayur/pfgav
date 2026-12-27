"""Monthly comparisons from the existing bounded weekly observations."""
from datetime import datetime, timedelta
import re


def sample(history, now):
    """Last seven days within the first page. Wall time is not billed runner time."""
    durations = []
    for run in history:
        if run.get("event") in ("pull_request", "pull_request_target"):
            continue
        if run.get("status") != "completed" or not run.get("run_started_at") or not run.get("updated_at"):
            continue
        start = datetime.fromisoformat(run["run_started_at"].replace("Z", "+00:00"))
        end = datetime.fromisoformat(run["updated_at"].replace("Z", "+00:00"))
        if now - timedelta(days=7) <= start <= end <= now:
            durations.append(int((end - start).total_seconds()))
    return len(durations), sum(durations), int(len(history) >= 100)


def trend(rows, state, prior, now, flags, inventory):
    month = now.strftime("%Y-%m")
    previous = prior.get("trend", {})
    last = previous.get("baseline", {})

    def keys(records):
        return {f"{r['repository_id']}/{r['workflow_id']}" for r in records
                if type(r.get("repository_id")) is int and type(r.get("workflow_id")) is int}

    active = keys(r for r in rows if r["classification"] == "ACTIVE_FAILURE")
    healthy = keys(r for r in rows if r["status"] == "HEALTHY" and r["runtime_health"] == "HEALTHY"
                   and r["controls"] in ("VERIFIED", "NOT_APPLICABLE") and r["run_id"])
    before = {k for k in last.get("active", []) if isinstance(k, str) and re.fullmatch(r"[0-9]+/[0-9]+", k)}
    baseline = dict(month=month, active=sorted(active))
    for key in ("sample_runs", "sample_elapsed_seconds", "capped_repositories"):
        value = state.get(key)
        baseline[key] = value if type(value) is int and value >= 0 else None
    if last.get("month") == month:
        return dict(baseline=dict(month=month, active=sorted(before), **{
            k: last[k] if type(last.get(k)) is int else None for k in
            ("sample_runs", "sample_elapsed_seconds", "capped_repositories")}))
    past = last.get("month", "")
    comparable = isinstance(past, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}", past) and past < month
    prior_seconds = last.get("sample_elapsed_seconds")
    current = baseline["sample_elapsed_seconds"]
    return dict(baseline=baseline, review=dict(
        compare_month=past if comparable else None,
        newly_active=sorted(active - before) if comparable else None,
        recovered=sorted(before & healthy) if comparable else None,
        unresolved=sorted(before & active) if comparable else None,
        unconfirmed=sorted(before - active - healthy) if comparable else None,
        sample_elapsed_seconds_delta=current - prior_seconds if comparable
        and type(current) is int and type(prior_seconds) is int else None,
        governance_faults=state["faults"], owner_review_prs=flags.get("MANDATORY_REVIEW"),
        restricted=[r["repository_id"] for r in inventory if r["review"] == "UNKNOWN_RESTRICTED"],
        external=[r["repository_id"] for r in inventory if r["external"]]))
