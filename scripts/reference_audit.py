# SPDX-License-Identifier: AGPL-3.0-only
"""Run anonymous reference pairs, or replay their snapshots without a network."""

import argparse
from collections import Counter
import json
from pathlib import Path
import time

from pfgav import __version__, core, github, measurement

COHORT = Path(__file__).resolve().parents[1] / "docs/empiricism/reference.json"
GROUPS = (1, 2, 3)
WIDTH = 4
STAGES = ("cold", "warm")
COUNTERS = ("requests", "reused", "conditional", "retries", "elapsed_ms")
INDICATORS = tuple(f"M{i:02d}" for i in range(1, 11))


def select(group):
    rows = core.read_json(COHORT)
    if (not isinstance(rows, list) or len(rows) != WIDTH * len(GROUPS)
            or any(not core.valid_id(r["id"]) or not core.target(r["target"])[1] for r in rows)
            or len({r["id"] for r in rows}) != len(rows)
            or len({r["target"].lower() for r in rows}) != len(rows)):
        raise ValueError("invalid reference set")
    if group is None:
        return rows
    if type(group) is not int or group not in GROUPS:
        raise ValueError("unknown group")
    return rows[(group - 1) * WIDTH:group * WIDTH]


def dimensions(snapshot):
    """Retain the PGI state. Eligibility describes this observation only."""
    result = {}
    for metric in snapshot["pgi"]["metrics"]:
        key = metric["indicator"]
        if key in measurement.LOCAL:
            scope = "LOCAL_RECEIPT_REQUIRED"
        elif key == "M07":
            scope = "COLLECTOR"
        elif metric["reason"] == "no_applicable_profile":
            scope = "NO_DECLARED_CONTROL"
        elif metric["reason"] == "no_conditional_get":
            scope = "NO_CONDITIONAL_REQUEST"
        else:
            scope = "DIRECT"
        result[key] = dict(scope=scope, **{k: metric[k] for k in (
            "state", "reason", "expected", "observed", "percent", "credibility")})
    if tuple(result) != INDICATORS:
        raise ValueError("incomplete PGI")
    return result


def observation(snapshot):
    keys = COUNTERS + ("status", "digest", "cache_hit_pct", "issues", "observed_at", "schema")
    return dict(**{k: snapshot[k] for k in keys}, dimensions=dimensions(snapshot))


def assess(spec, cold, warm):
    """Recompute the pair from bound receipts, including partial and negative outcomes."""
    owner, repo = core.target(spec["target"])
    result = dict(status="UNKNOWN", observations=[observation(cold), observation(warm)])
    for snap in (cold, warm):
        if (snap["owner"] != owner or snap["coverage"]["total"] != 1
                or any((r["name"], r["id"], r["profile"]) != (repo, spec["id"], spec["profile"])
                       for r in snap["repositories"])):
            raise ValueError("snapshot scope mismatch")
    if cold["status"] != "PASS" or warm["status"] != "PASS":
        return dict(result, reason="incomplete_or_blocked")
    one, two = cold["repositories"][0], warm["repositories"][0]
    if one["sha"] != two["sha"]:
        return dict(result, reason="revision_changed")
    if (cold["inputs"] != warm["inputs"] or one["binding"] != two["binding"]
            or any(one[k] != two[k] for k in ("protected", "archived", "status"))):
        return dict(result, status="FAIL", reason="observation_changed")
    if (cold["conditional"] or (one["etag"] is not None) != bool(warm["conditional"])
            or warm["reused"] and one["etag"] != two["etag"]):
        return dict(result, status="FAIL", reason="validator_conflict")
    return dict(result, status="PASS", sha=two["sha"], protected=two["protected"])


def sample(spec, folder, client):
    owner, repo = core.target(spec["target"])
    record = dict(spec, status="UNKNOWN")
    start, counts = time.monotonic_ns(), client.counters()
    try:
        metadata, _ = client.get(f"/repos/{owner}/{repo}")
        if (not core.valid_id(metadata["id"]) or metadata["id"] != spec["id"]
                or metadata["private"] is not False or metadata["visibility"] != "public"
                or metadata["full_name"] != spec["target"] or metadata["language"] != spec["language"]
                or metadata["owner"]["type"] != spec["owner_type"]
                or type(metadata["size"]) is not int or metadata["size"] < 0):
            record.update(status="BLOCKED", reason="cohort_drift")
        else:
            record.update(size_kib=metadata["size"])
    except github.Unavailable as exc:
        record["reason"] = exc.reason
    except (KeyError, TypeError):
        record["reason"] = "incomplete"
    record["preflight"] = core.telemetry(client, counts, start)
    if "reason" in record:
        return record
    args = dict(expected={repo: spec["id"]}, profiles={repo: spec["profile"]})
    receipts, previous = [], None
    for stage in STAGES:
        snap = core.audit(client, owner, cache=previous, **args)
        previous = folder / f"{spec['id']}-{stage}.json"
        previous.write_text(json.dumps(snap, indent=2), encoding="utf-8")
        receipts.append(core.load_snapshot(previous))
    return dict(record, **assess(spec, *receipts))


def probe(specs, client):
    """Probe first-page boundaries separately, never adding a target to audit scope."""
    owner = next(core.target(r["target"])[0] for r in specs if r["owner_type"] == "Organization")
    ids = []
    start, counts = time.monotonic_ns(), client.counters()
    reason = None
    try:
        for page in (1, 2):
            rows, _ = client.get(f"/users/{owner}/repos?type=owner&sort=full_name&per_page=1&page={page}")
            if not isinstance(rows, list) or len(rows) != 1:
                raise github.Unavailable("incomplete")
            row = rows[0]
            if (row["owner"]["login"] != owner or not core.valid_id(row["id"]) or row["id"] in ids
                    or row["private"] is not False or row["visibility"] != "public"):
                raise github.Unavailable("identity")
            ids.append(row["id"])
    except github.Unavailable as exc:
        reason = exc.reason
    except (KeyError, TypeError):
        reason = "incomplete"
    return dict(owner=owner, ids=ids, reason=reason, **core.telemetry(client, counts, start))


def summarize(rows):
    observed = [r for r in rows if "observations" in r]
    sizes = [r["size_kib"] for r in observed]
    stages = {}
    for i, stage in enumerate(STAGES):
        items = [r["observations"][i] for r in observed]
        cost = {k: sum(s[k] for s in items) for k in COUNTERS}
        gaps = Counter(k for item in items for k, d in item["dimensions"].items() if d["percent"] is None)
        stages[stage] = dict(cost=cost, gaps={k: gaps[k] for k in INDICATORS})
    return dict(planned=len(rows), measured=len(observed), matched=sum(r["status"] == "PASS" for r in rows),
                size_range_kib=[min(sizes), max(sizes)] if sizes else None,
                preflight={k: sum(r["preflight"][k] for r in rows) for k in COUNTERS}, **stages)


def collect(folder, group, client, pagination=False):
    specs = select(group)
    folder.mkdir(parents=True, exist_ok=False)
    rows = [sample(spec, folder, client) for spec in specs]
    pages = probe(specs, client) if pagination else None
    ok = all(r["status"] == "PASS" for r in rows) and (not pages or pages["reason"] is None)
    data = dict(version=__version__, group=group, cohort_digest=core.digest(core.read_json(COHORT)),
                requests=client.requests, budget=client.budget, samples=rows, pagination=pages,
                summary=summarize(rows), passed=ok)
    (folder / "cohort.json").write_text(json.dumps(dict(data, digest=core.digest(data)), indent=2), encoding="utf-8")
    return data


def replay(folder):
    data = core.read_json(folder / "cohort.json")
    stamp = data.pop("digest")
    specs = select(data["group"])
    if (stamp != core.digest(data) or data["cohort_digest"] != core.digest(core.read_json(COHORT))
            or len(specs) != len(data["samples"]) or data["passed"] is not True):
        raise ValueError("unverified or incomplete cohort")
    for spec, row in zip(specs, data["samples"]):
        pair = [core.load_snapshot(folder / f"{spec['id']}-{stage}.json") for stage in STAGES]
        if (any(s["budget"] != data["budget"] for s in pair) or row["status"] != "PASS"
                or type(row["size_kib"]) is not int or row["size_kib"] < 0
                or any(row[k] != v for k, v in spec.items())
                or any(row[k] != v for k, v in assess(spec, *pair).items())):
            raise ValueError("inconsistent sample")
    summary = summarize(data["samples"])
    total = summary["preflight"]["requests"] + sum(summary[k]["cost"]["requests"] for k in STAGES)
    pages = data["pagination"]
    if pages is not None:
        owner = next(core.target(r["target"])[0] for r in specs if r["owner_type"] == "Organization")
        if (pages["reason"] is not None or pages["owner"] != owner or len(pages["ids"]) != 2
                or not all(core.valid_id(n) for n in pages["ids"]) or len(set(pages["ids"])) != 2
                or pages["requests"] != 2 + pages["retries"]):
            raise ValueError("invalid paging probe")
        total += pages["requests"]
    if (summary != data["summary"] or total != data["requests"] or total > data["budget"]
            or any(r["preflight"]["requests"] != 1 + r["preflight"]["retries"] for r in data["samples"])):
        raise ValueError("inconsistent cost")
    return data


def combine(folders):
    groups = [replay(folder) for folder in folders]
    if (len(groups) != len(GROUPS) or {g["group"] for g in groups} != set(GROUPS)
            or len({g["version"] for g in groups}) != 1 or not all(g["pagination"] for g in groups)):
        raise ValueError("need three distinct groups with paging and the same client version")
    rows = [r for group in sorted(groups, key=lambda g: g["group"]) for r in group["samples"]]
    return dict(version=groups[0]["version"], requests=sum(g["requests"] for g in groups),
                pagination_requests=sum(g["pagination"]["requests"] for g in groups),
                summary=summarize(rows), passed=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--budget", type=int)
    parser.add_argument("--group", type=int, choices=GROUPS)
    parser.add_argument("--pagination", action="store_true")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--replay", action="store_true")
    modes.add_argument("--combine", type=Path, nargs=2, metavar=("SECOND", "THIRD"))
    args = parser.parse_args(argv)
    try:
        if args.replay or args.combine:
            if args.group is not None or args.budget is not None or args.pagination:
                parser.error("offline modes take directories only")
            data = replay(args.output) if args.replay else combine([args.output, *args.combine])
        else:
            budget = args.budget if args.budget is not None else (30 if args.group else 60)
            data = collect(args.output, args.group, github.GitHub(budget), args.pagination)
    except (OSError, TypeError, ValueError, KeyError, IndexError) as exc:
        parser.error(str(exc))
    print(json.dumps(data))
    return 0 if data["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
