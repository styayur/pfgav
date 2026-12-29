# SPDX-License-Identifier: AGPL-3.0-only
"""Bind a scheduled run to a reviewed slot. No dispatch, retry or extrapolation."""

from . import core, measurement
from .github import Unavailable


def collect(client, snapshot, workflow_id, run_id, due, window_seconds):
    at = core.now()
    if (not all(map(core.valid_id, (workflow_id, run_id, window_seconds))) or window_seconds > 86400
            or not at - core.TTL < measurement._timestamp(due) <= at
            or not snapshot["coverage"]["complete"] or len(snapshot["repositories"]) != 1):
        raise ValueError("invalid slot or subject")
    row, = snapshot["repositories"]
    key = f"workflow-{workflow_id}"
    plan = {"M06": {key: dict(due=due, window_seconds=window_seconds)}}
    proof = dict(version=measurement.VERSION, repository_id=row["id"], sha=row["sha"],
                 audit_digest=snapshot["digest"], manifest=plan,
                 manifest_digest=core.digest([row["id"], row["sha"], plan]), receipts=[])
    measurement.evaluate(snapshot, proof)
    name = snapshot["owner"] + "/" + row["name"]
    reason = "missing"
    try:
        run, _ = client.get(f"/repos/{name}/actions/runs/{run_id}")
        repository = run["repository"]
        if (repository["id"] != row["id"] or repository["private"] is not False
                or repository["full_name"].lower() != name.lower()
                or run["id"] != run_id or run["workflow_id"] != workflow_id
                or not all(core.valid_id(x) for x in (run["id"], run["workflow_id"], repository["id"]))
                or run["head_sha"] != row["sha"]):
            raise Unavailable("identity")
        if run["event"] != "schedule":
            reason = "not_scheduled"
        elif run["status"] == "completed" and run["conclusion"] in ("success", "failure", "cancelled"):
            started = measurement._timestamp(run["run_started_at"])
            if not at - core.TTL < started <= core.now():
                raise Unavailable("incomplete")
            facts = dict(run_id=run_id, event="schedule", started=run["run_started_at"],
                         attempt=run["run_attempt"], outcome=run["conclusion"])
            if not core.valid_id(facts["attempt"]):
                raise Unavailable("incomplete")
            proof["receipts"].append(dict(indicator="M06", unit=key, receipt_sha256=core.digest(run),
                                          observed_at=core.now().strftime("%Y-%m-%dT%H:%M:%SZ"), facts=facts))
            reason = "observed"
    except Unavailable as exc:
        reason = exc.reason
    except (ValueError, AttributeError, KeyError, TypeError):
        reason = "incomplete"
    metric = measurement.evaluate(snapshot, proof)["metrics"][5]
    status = ("BLOCKED" if reason == "identity" or metric["state"] == "FAIL" else
              "RESTRICTED" if reason == "restricted" else
              "PARTIAL" if not proof["receipts"] else snapshot["status"])
    return dict(status=status, reason=reason, metric=metric, requests=client.requests), proof
