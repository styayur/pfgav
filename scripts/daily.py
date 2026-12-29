"""Observe current public failures. Persist a typed snapshot only on change."""
import base64
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
from urllib.parse import quote

import yaml

from audit_portfolio import gh_json, is_error
from automation_health import pages_version
from autonomy import FAILURES
from closure import fixes, schedule_runs
from incremental import CENTRAL, previous_audit, verified_archive
from observation_scope import verify
from schedule_health import evaluate
from sentinel import monitor

ROOT = Path(__file__).resolve().parents[1]


def previous_watch():
    base = f"repos/{CENTRAL}/actions"
    data = gh_json([f"{base}/workflows/assurance-watchdog.yml/runs?branch=main&status=success&per_page=40"])
    runs = {r["id"]: r for r in data["workflow_runs"]
            if r["event"] in ("schedule", "workflow_dispatch") and r["head_branch"] == "main"
            and r["path"] == ".github/workflows/assurance-watchdog.yml" and r["conclusion"] == "success"
            and r["head_repository"]["full_name"] == CENTRAL}
    files = gh_json([f"{base}/artifacts?name=public-watch&per_page=100"])
    for a in sorted(files["artifacts"], key=lambda a: a["id"], reverse=True):
        run = runs.get(a["workflow_run"]["id"])
        if (run and not a["expired"] and a["name"] == "public-watch"
                and a["workflow_run"]["head_sha"] == run["head_sha"]):
            with verified_archive(a) as zipfile:
                return json.loads(zipfile.read("watch.json"))
    return {}


def required_runs(history, wid, branch, sha):
    """A dispatch at the same SHA cannot recover a missed or failed push."""
    def expected(run):
        return ("dynamic" if run["path"].startswith("dynamic/github-code-scanning/") else "push")

    return sorted((r for r in history if r["workflow_id"] == wid and r["head_sha"] == sha
                   and r["head_branch"] == branch and r["event"] == expected(r)),
                  key=lambda r: (r["created_at"], r["id"]), reverse=True)


def signals(repo, rows, now, approved):
    name = repo["full_name"]
    branch = quote(repo["default_branch"], safe="")
    base = f"repos/{name}/"
    result = {}
    default = gh_json([base + "branches/" + branch])
    sha = default["commit"]["sha"]
    if repo["name"] != "styayur" and default.get("protected") is not True:
        result["branch"] = "unprotected" if default.get("protected") is False else "unverified"
    for service in ("code-scanning", "dependabot"):
        alerts = gh_json([base + service + "/alerts?state=open&per_page=100"], paginate=True)
        if is_error(alerts):
            raise ValueError("Alert evidence unavailable")
        if alerts:
            if service == "dependabot":
                result["fixes"] = fixes(alerts)
            ids = sorted((a["number"], a.get("updated_at")) for a in alerts)
            result[service] = [len(ids), hashlib.sha256(json.dumps(ids).encode()).hexdigest()]
    if repo["has_pages"]:
        status = pages_version(repo["name"], approved.get(name))
        if status not in ("match", "not_configured"):
            result["pages"] = status
    actions = base + "actions/"
    page = gh_json([actions + f"runs?branch={branch}&per_page=100"])
    history = page["workflow_runs"]
    for row in rows:
        wid = row["workflow_id"]
        key = str(wid)
        if row["expectation"] in ("INTENTIONALLY_DISABLED", "RETIRED"):
            continue
        runs = sorted((r for r in history if r["workflow_id"] == wid and r["head_sha"] == sha
                       and r["event"] not in ("pull_request", "pull_request_target")),
                      key=lambda r: (r["created_at"], r["id"]), reverse=True)
        if runs and runs[0]["conclusion"] in FAILURES:
            result[key] = ["failure", sha, runs[0]["conclusion"]]
        if row["expectation"].startswith("REQUIRED_"):
            runs = required_runs(runs, wid, repo["default_branch"], sha)
            if not runs and len(history) == 100:
                page = gh_json([actions + f"workflows/{wid}/runs?branch={branch}&head_sha={sha}&per_page=100"])
                runs = required_runs(page["workflow_runs"], wid, repo["default_branch"], sha)
            if not runs or runs[0]["conclusion"] != "success":
                result[key] = ["head_unverified", sha,
                               (runs[0]["conclusion"] or runs[0]["status"]) if runs else None]
        if not row["expectation"].startswith("SCHEDULED_"):
            continue
        wf = gh_json([actions + f"workflows/{wid}"])
        if wf["id"] != wid or not wf["path"].startswith(".github/workflows/"):
            raise ValueError("Workflow identity changed")
        if wf["state"] != "active":
            result[key] = ["schedule_disabled"]
            continue
        path = quote(wf["path"], safe="/")
        blob = gh_json([base + f"contents/{path}?ref={sha}"])
        cron = yaml.load(base64.b64decode(blob["content"]), Loader=yaml.BaseLoader)["on"]["schedule"]
        natural = schedule_runs(history, wid, lambda: gh_json([
            actions + f"workflows/{wid}/runs?event=schedule&branch={branch}&per_page=20"]))
        if any(r["workflow_id"] != wid or r["event"] != "schedule"
               or r["head_branch"] != repo["default_branch"] for r in natural):
            raise ValueError("Schedule receipt identity changed")
        receipts = []
        warnings, _ = evaluate(cron, natural, now, registered=wf["created_at"], receipts=receipts)
        if natural and natural[0].get("conclusion") in FAILURES:
            warnings.append("natural_" + natural[0]["conclusion"])
        if warnings:
            result.setdefault(key, []).extend(sorted(set(warnings)))
            # Identical overdue flags can refer to distinct missed slots. Keep
            # the newest natural attempt separate from the matched receipt.
            last = natural[0] if natural else {}
            result.setdefault("schedules", {})[key] = dict(
                windows=receipts, latest=last.get("id"), attempt=last.get("run_attempt"))
    return result


def observe(now):
    repos = gh_json(["installation/repositories?per_page=100"])["repositories"]
    verify(json.loads((ROOT / "policy/observation-scope.json").read_text()), repos)
    prior = previous_audit(gh_json)
    if not prior.get("rows"):
        print("::warning::Weekly inventory unavailable. Workflow coverage is unverified.")
    approved = json.loads((ROOT / "policy/pages-revisions.json").read_text())
    state = {"services": monitor(now), "repositories": {}}
    for repo in repos:
        if repo["archived"] or repo["fork"]:
            continue
        rid = repo["id"]
        rows = [r for r in prior.get("rows", []) if r["repository_id"] == rid]
        try:
            status = signals(repo, rows, now, approved)
            if not rows:
                status["observation"] = "coverage_unverified"
        except Exception:
            # A failed read is local to this repository and cannot clear a prior incident.
            status = {"observation": "unavailable"}
        state["repositories"][str(rid)] = status
    return state


def publish(old, new, folder):
    changed = sorted(int(k) for k, v in new["repositories"].items()
                     if v != old.get("repositories", {}).get(k))
    if old != new:
        (folder / "watch.json").write_text(json.dumps(new, sort_keys=True))
        print("Observation changed for public repository IDs", changed)
        for rid in changed:
            current = new["repositories"][str(rid)]
            prior = old.get("repositories", {}).get(str(rid), {})
            if (current.get("fixes", {}).get("patch_available")
                    and current["fixes"] != prior.get("fixes")):
                print(f"::warning::Patched dependency available for repository {rid}. Verify native update PRs.")
            if current:
                print(f"::warning::Inspect changed public signals for repository {rid}.")
        if any(v != "OK" for v in new["services"].values()):
            print("::warning::Scheduled governance evidence incomplete.")
        print("Scheduled services", new["services"])
        with open(os.environ["GITHUB_OUTPUT"], "a") as out:
            print("changed=true", file=out)
    return any(v.get("observation") for v in new["repositories"].values())


if __name__ == "__main__":
    try:
        if publish(previous_watch(), observe(datetime.now(timezone.utc)), Path(os.environ["RUNNER_TEMP"])):
            raise SystemExit("Incomplete daily observations. Check the affected repository IDs.")
    except Exception:
        raise SystemExit("Daily observation unavailable. Check scope and evidence access.")
