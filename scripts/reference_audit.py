# SPDX-License-Identifier: AGPL-3.0-only
"""Replay a small cross-owner public cohort using the installed PFGAV client."""

import argparse
import json
from pathlib import Path

from pfgav import core, github

COHORT = Path(__file__).resolve().parents[1] / "docs/empiricism/reference.json"


def sample(spec, folder, client):
    owner, repo = core.target(spec["target"])
    record = dict(spec, status="UNKNOWN")
    try:
        metadata, _ = client.get(f"/repos/{owner}/{repo}")
        if (metadata["id"] != spec["id"] or metadata["private"] is not False
                or metadata["visibility"] != "public" or metadata["full_name"] != spec["target"]
                or metadata["language"] != spec["language"] or metadata["owner"]["type"] != spec["owner_type"]
                or type(metadata["size"]) is not int or metadata["size"] < 0):
            return dict(record, status="BLOCKED", reason="cohort_drift")
        record.update(size_kib=metadata["size"])
        args = dict(expected={repo: spec["id"]}, profiles={repo: spec["profile"]})
        cold = core.audit(client, owner, **args)
        path = folder / f"{spec['id']}-cold.json"
        path.write_text(json.dumps(cold, indent=2), encoding="utf-8")
        core.load_snapshot(path)
        warm = core.audit(client, owner, cache=path, **args)
        path = folder / f"{spec['id']}-warm.json"
        path.write_text(json.dumps(warm, indent=2), encoding="utf-8")
        core.load_snapshot(path)
        record["observations"] = [{k: audit[k] for k in (
            "status", "digest", "requests", "reused", "conditional", "elapsed_ms", "cache_hit_pct", "issues"
        )} for audit in (cold, warm)]
        if cold["status"] != "PASS" or warm["status"] != "PASS":
            return dict(record, reason="incomplete_or_blocked")
        one, two = cold["repositories"][0], warm["repositories"][0]
        if one["sha"] != two["sha"]:
            return dict(record, reason="revision_changed")
        if any(one[k] != two[k] for k in ("id", "name", "protected", "archived", "status")):
            return dict(record, status="FAIL", reason="observation_changed")
        return dict(record, status="PASS", sha=two["sha"], protected=two["protected"])
    except github.Unavailable as exc:
        return dict(record, reason=exc.reason)
    except (KeyError, TypeError, ValueError):
        return dict(record, reason="incomplete")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--budget", type=int, default=30)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    client = github.GitHub(args.budget)
    rows = [sample(spec, args.output, client) for spec in core.read_json(COHORT)]
    ok = bool(rows) and all(r["status"] == "PASS" for r in rows)
    data = dict(requests=client.requests, budget=client.budget, samples=rows, passed=ok)
    (args.output / "cohort.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(json.dumps(data))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
