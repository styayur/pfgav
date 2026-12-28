# SPDX-License-Identifier: AGPL-3.0-only
"""Anonymous Actions consumption for one immutable run attempt."""

import re
import time

from . import core
from .github import Unavailable


def _require(condition, issue="incomplete"):
    if not condition:
        raise Unavailable(issue)


def _receipt(record, repository_id, run_id, attempt, sha):
    if record is None:
        return None
    if (not isinstance(record, dict) or set(record) != {
            "repository_id", "run_id", "attempt", "sha", "currency", "amount_micros", "receipt_sha256"}
            or not all(core.valid_id(record[k]) for k in ("repository_id", "run_id", "attempt"))
            or (repository_id, run_id, attempt, sha) != (
                record["repository_id"], record["run_id"], record["attempt"], record["sha"])
            or type(record["amount_micros"]) is not int or not 0 <= record["amount_micros"] < 2**53
            or not isinstance(record["currency"], str) or not re.fullmatch("[A-Z]{3}", record["currency"])
            or not isinstance(record["receipt_sha256"], str) or not core.HEX.fullmatch(record["receipt_sha256"])):
        raise ValueError("invalid billing receipt")
    # The charge, receipt fingerprint and billing metadata remain in the local file.
    # CLI and CI logs carry only the result of matching it to this attempt.
    return "LOCAL_RECEIPT_MATCHED"


def local_charge(observation, billing):
    """Return the observed charge in memory only, without exposing receipt contents to logs."""
    if observation["status"] != "PASS" or billing is None:
        return None
    _receipt(billing, observation["repository_id"], observation["run_id"],
             observation["attempt"], observation["sha"])
    return {"currency": billing["currency"], "amount_micros": billing["amount_micros"]}


def measure_run(client, target, run_id, *, billing=None):
    """Sum completed job durations. Keep incomplete observations separate from billing."""
    owner, repo = core.target(target)
    if not repo or not core.valid_id(run_id):
        raise ValueError("provide a repository and run ID")
    start, counters = time.monotonic_ns(), client.counters()
    rows, issues = core.discover(client, owner, repo)
    data = dict(repository_id=None, run_id=run_id, attempt=None, sha=None, jobs_expected=None,
                completed_jobs=0, skipped_jobs=0, observed_job_seconds=None, billed=None)
    seen = set()
    if rows and not issues:
        rid = data["repository_id"] = rows[0]["id"]
        path = f"/repos/{owner}/{repo}/actions/runs/{run_id}"
        try:
            run, _ = client.get(path)
            source = run["repository"]
            _require(core.valid_id(run["id"]) and run["id"] == run_id
                     and core.valid_id(source["id"]) and source["id"] == rid
                     and source["private"] is False and source["full_name"].lower() == target.lower(),
                     "identity")
            attempt, sha = run["run_attempt"], run["head_sha"]
            _require(core.valid_id(attempt) and core.SHA.fullmatch(sha))
            data.update(attempt=attempt, sha=sha)
            if run["status"] != "completed":
                issues.add("incomplete")
            page = 1
            while True:
                part, _ = client.get(f"{path}/attempts/{attempt}/jobs?per_page=100&page={page}")
                total, jobs = part["total_count"], part["jobs"]
                _require(core.valid_id(total) and isinstance(jobs, list) and
                         len(jobs) == min(100, total - len(seen)) and data["jobs_expected"] in (None, total))
                data["jobs_expected"] = total
                for job in jobs:
                    _require(core.valid_id(job["id"]) and job["id"] not in seen
                             and core.valid_id(job["run_id"]) and job["run_id"] == run_id
                             and core.valid_id(job["run_attempt"]) and job["run_attempt"] == attempt
                             and job["head_sha"] == sha, "identity")
                    seen.add(job["id"])
                    if job["status"] != "completed" or job["conclusion"] is None:
                        issues.add("incomplete")
                    elif job["conclusion"] == "skipped":
                        data["skipped_jobs"] += 1
                    elif job["completed_at"] and job["started_at"]:
                        delta = core.instant(job["completed_at"]) - core.instant(job["started_at"])
                        _require(delta.total_seconds() >= 0)
                        data["observed_job_seconds"] = (data["observed_job_seconds"] or 0) + int(delta.total_seconds())
                        data["completed_jobs"] += 1
                    else:
                        issues.add("incomplete")
                if len(seen) == total:
                    break
                page += 1
        except Unavailable as exc:
            issues.add(exc.reason)
        except (AttributeError, KeyError, TypeError, ValueError):
            issues.add("incomplete")
        if not issues:
            data["billed"] = _receipt(billing, rid, run_id, attempt, sha)
    status = ("BLOCKED" if {"redirect", "identity"} & issues else "RESTRICTED" if "restricted" in issues
              else "PARTIAL" if issues else "PASS")
    return dict(data, status=status, issues=sorted(issues), jobs_seen=len(seen),
                observed_at=core.now().strftime("%Y-%m-%dT%H:%M:%SZ"), **core.telemetry(client, counters, start))
