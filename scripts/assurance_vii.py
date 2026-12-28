# SPDX-License-Identifier: AGPL-3.0-only
"""Read-only follow-up on the Foundation audit. The JSON output is operator-only."""
import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
from urllib.parse import quote
from zipfile import ZipFile

import yaml

from audit_portfolio import ROOT, gh_json, is_error
from incremental import verified_archive
from observation_scope import verify
from schedule_health import evaluate

BASELINE = {
    "id": 18065365196, "size_in_bytes": 147707, "run": 52327912193,
    "digest": "sha256:7aeeaed1302a008680cb85b3b749835c6a8cc2bf33ed1a09bc5fca573e665925",
}
ADVISORY = "GHSA-rr9w-vmjp-9cg9"


def baseline(path=None):
    """Use the original observation set even when hosted retention expires."""
    if path is None:
        archive = verified_archive(BASELINE)
    else:
        with path.open("rb") as source:
            data = source.read(BASELINE["size_in_bytes"] + 1)
        if "sha256:" + hashlib.sha256(data).hexdigest() != BASELINE["digest"]:
            raise ValueError("Unexpected Foundation archive")
        archive = ZipFile(io.BytesIO(data))
    with archive:
        rows = json.loads(archive.read("automation-health.json"))
        inventory = json.loads(archive.read("portfolio-inventory.json"))
    failures = [r for r in rows if r["classification"] == "ACTIVE_FAILURE"]
    counts = {r["repository_id"]: r["alerts"]["dependabot_alerts"] for r in inventory["repositories"]}
    return failures, counts


def alerts(result):
    if is_error(result):
        return dict(state="UNKNOWN", reason=result["_category"], http=result["_http_status"], count=None)
    try:
        if not isinstance(result, list):
            raise ValueError
        items = []
        for a in result:
            number = a["number"]
            if type(number) is not int or number <= 0 or a["state"] != "open":
                raise ValueError
            advisory = a["security_advisory"]
            patch = a["security_vulnerability"]["first_patched_version"]
            items.append(dict(number=number, advisory=advisory["ghsa_id"], severity=advisory["severity"],
                              patch=patch["identifier"] if patch else None, updated=a["updated_at"]))
        if len(items) != len({a["number"] for a in items}):
            raise ValueError
    except (ValueError, TypeError, KeyError):
        return dict(state="UNKNOWN", reason="INVALID_RESPONSE", count=None)
    return dict(state="OBSERVED", count=len(items), open=items)


def branch_review(branches, pulls, repository_id, default):
    """Review PR and branch identities separately. Never infer a deletion grant."""
    by_name = {b["name"]: b for b in branches}
    if default not in by_name or len(by_name) != len(branches):
        raise ValueError("Branch inventory conflict")
    same_repo = [p for p in pulls if (p["head"]["repo"] or {}).get("id") == repository_id]
    names = (set(by_name) | {p["head"]["ref"] for p in same_repo}) - {default}
    result = []
    for name in sorted(names):
        branch = by_name.get(name)
        sha = branch["commit"]["sha"] if branch else None
        related = [p for p in same_repo if p["head"]["ref"] == name]
        references = [p["number"] for p in pulls if p["state"] == "open" and
                      (p["base"]["ref"] == name or p in related)]
        matches = [p for p in related if p["head"]["sha"] == sha and p["merged_at"]
                   and p["state"] == "closed" and p["merge_commit_sha"]
                   and p["base"]["ref"] == default and p["base"]["repo"]["id"] == repository_id]
        if not branch:
            state = "REF_ABSENT"
        elif branch["protected"] or references:
            state = "IN_USE"
        elif len(matches) == len(related) == 1:
            state = "MERGED_MATCH"
        else:
            state = "UNRESOLVED"
        result.append(dict(ref=name, sha=sha, state=state, open_references=references,
                           cleanup_authorized=False, prs=[
                               dict(number=p["number"], sha=p["head"]["sha"], base=p["base"]["ref"],
                                    state=p["state"], draft=p.get("draft"), merged_at=p["merged_at"],
                                    merge_sha=p["merge_commit_sha"] if p["merged_at"] else None)
                               for p in related]))
    return result


def advisory_status(record):
    if not isinstance(record, dict) or record.get("ghsa_id") != ADVISORY:
        return "UNKNOWN"
    try:
        matches = [v for v in record["vulnerabilities"]
                   if v["package"]["ecosystem"] == "pip" and v["package"]["name"].lower() == "pillow"]
        if record["withdrawn_at"]:
            return "REASSESS_WITHDRAWAL"
        if not matches:
            return "UNKNOWN"
        patches = {v["first_patched_version"] for v in matches}
        if patches == {None}:
            return "NO_LISTED_FIX"
        if len(patches) == 1 and all(type(p) is str and p for p in patches):
            return "RETEST_NATIVE"
    except (KeyError, TypeError, AttributeError):
        pass
    return "UNKNOWN"


def receipt(run):
    return {k: run[k] for k in ("id", "event", "head_sha", "created_at", "conclusion", "run_attempt")}


def recheck(base, row, branch, head, now):
    """Keep required head events separate from the latest natural schedule."""
    wid = row["workflow_id"]
    prefix = f"{base}actions/workflows/{wid}"
    wf = gh_json([prefix])
    if wf["id"] != wid or wf["state"] != "active":
        return {"state": "UNKNOWN", "reason": "WORKFLOW_CHANGED"}
    expectation = row["expectation"]
    query = f"{prefix}/runs?branch={quote(branch, safe='')}&per_page=20"
    if expectation.startswith("SCHEDULED_"):
        path = wf["path"]
        if not path.startswith(".github/workflows/") or ".." in path.split("/"):
            raise ValueError("Unexpected workflow path")
        source = gh_json([base + f"contents/{quote(path)}?ref={head}"])
        entries = yaml.load(base64.b64decode(source["content"]), Loader=yaml.BaseLoader)["on"]["schedule"]
        runs = gh_json([query + "&event=schedule"])["workflow_runs"]
        natural = [r for r in runs if r["event"] == "schedule" and r["workflow_id"] == wid
                   and r["head_branch"] == branch]
        problems, due = evaluate(entries, natural, now, registered=wf["created_at"])
        state = "OVERDUE" if problems else "OBSERVED"
        if not natural or natural[0]["conclusion"] != "success":
            state = "NOT_VERIFIED"
        return dict(state=state, signals=problems, next_due=due, schedule=entries,
                    latest=receipt(natural[0]) if natural else None)
    required = expectation.startswith("REQUIRED_")
    event = "dynamic" if wf["path"].startswith("dynamic/") else "push"
    if required:
        query += f"&event={event}&head_sha={head}"
    history = gh_json([query])["workflow_runs"]
    current = next((r for r in history if r["workflow_id"] == wid and r["head_branch"] == branch
                    and r["head_sha"] == head and (not required or r["event"] == event)), None)
    state = "OBSERVED" if current and current["conclusion"] == "success" else "NOT_VERIFIED"
    # A single successful run cannot clear failed updates in other directories.
    if row.get("failed_update_ids"):
        state = "REVIEW_DIRECTORIES"
    return dict(state=state, latest=receipt(current) if current else None, workflow=wf["path"])


def observe(repo, failures, counts, now):
    rid, name, branch = repo["id"], repo["name"], repo["default_branch"]
    old = [r for r in failures if r["repository_id"] == rid]
    base = f"repos/styayur/{name}/"
    default = gh_json([base + "branches/" + quote(branch, safe="")])
    head = default.get("commit", {}).get("sha")
    result = dict(id=rid, name=name, branch=branch, sha=head, archived=repo["archived"], fork=repo["fork"],
                  baseline_alerts=counts.get(rid), in_baseline=rid in counts, workflows=[])
    result["alerts"] = alerts(gh_json([base + "dependabot/alerts?state=open&per_page=100"], paginate=True))
    for row in old:
        try:
            current = recheck(base, row, branch, head, now) if head else {"state": "UNKNOWN"}
        except (ValueError, KeyError, TypeError, AttributeError, OverflowError, yaml.YAMLError):
            current = {"state": "UNKNOWN", "reason": "EVIDENCE_UNAVAILABLE"}
        result["workflows"].append(dict(baseline=row, current=current))
    if name == "OPin":
        try:
            branches = gh_json([base + "branches?per_page=100"], paginate=True)
            pulls = gh_json([base + "pulls?state=all&per_page=100"], paginate=True)
            if not any(b["name"] == branch and b["commit"]["sha"] == head for b in branches):
                raise ValueError("Head changed")
            result["branches"] = branch_review(branches, pulls, rid, branch)
        except (ValueError, KeyError, TypeError):
            result["branches"] = None
    return result


def collect(path):
    now = datetime.now(timezone.utc)
    failures, counts = baseline(path)
    scope = json.loads((ROOT / "policy/observation-scope.json").read_bytes())
    repos = gh_json(["users/styayur/repos?type=owner&per_page=100"], paginate=True)
    verify(scope, repos)
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows = list(pool.map(lambda r: observe(r, failures, counts, now), repos))
    advisory = gh_json([f"advisories/{ADVISORY}"])
    final = gh_json(["users/styayur/repos?type=owner&per_page=100"], paginate=True)
    verify(scope, final)
    return dict(started=now.isoformat(), ended=datetime.now(timezone.utc).isoformat(),
                baseline=BASELINE, missing_baseline_ids=sorted(set(counts) - set(scope.values())),
                repositories=rows, upstream=dict(id=ADVISORY, state=advisory_status(advisory),
                                                 updated=advisory.get("updated_at")))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, help="Previously saved Foundation audit ZIP")
    parser.add_argument("--output", type=Path, required=True, help="New operator file outside this checkout")
    args = parser.parse_args()
    if args.output.resolve().is_relative_to(ROOT) or args.output.exists():
        parser.error("Select a new local file outside the checkout")
    data = collect(args.baseline)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, indent=2)
        stream.write("\n")
    print("Recorded public repositories:", len(data["repositories"]))
