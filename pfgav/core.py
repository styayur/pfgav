# SPDX-License-Identifier: AGPL-3.0-only
"""Scope public facts before collecting evidence. Keep each decision independent."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import platform
import re
import sys
import time
from urllib.parse import quote

from . import __version__
from .github import API, ETAG, PROBLEMS, UNCHANGED, Unavailable
from .measurement import PROTECTED, measure, measure_v01

OWNER = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9_-]{0,37}[A-Za-z0-9])?")
NAME = re.compile(r"[A-Za-z0-9_.-]{1,100}")
SHA = re.compile(r"[0-9a-f]{40}")
HEX = re.compile(r"[0-9a-f]{64}")
PROFILES = PROTECTED | {"public", "documentation", "experiment", "archived"}
LEGACY = "foundation-0.1"
POLICY = "empiricism-0.2"
GATES = tuple(f"G{i}" for i in range(1, 10))
FOUNDATION = tuple(f"F{i}" for i in range(1, 15))
EMPIRICISM = tuple(f"E{i:02d}" for i in range(1, 11))
TTL = timedelta(days=1)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def now():
    return datetime.now(timezone.utc).replace(microsecond=0)


def instant(value):
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def _invalid_number(_):
    raise ValueError("invalid JSON number")


def read_json(path):
    def unique(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ValueError("conflicting keys")
        return result

    with Path(path).open("rb") as stream:
        data = stream.read(16 * 1024**2 + 1)
    if len(data) > 16 * 1024**2:
        raise ValueError("file exceeds observation limit")
    try:
        return json.loads(data.decode("utf-8-sig"), object_pairs_hook=unique, parse_constant=_invalid_number)
    except RecursionError:
        raise ValueError("invalid JSON depth") from None


def valid_id(n):
    return type(n) is int and 0 < n <= 2**53 - 1


def valid_name(name):
    return isinstance(name, str) and NAME.fullmatch(name) and name not in (".", "..")


def target(value):
    if not isinstance(value, str):
        raise ValueError("expected OWNER or OWNER/REPO")
    owner, sep, repo = value.partition("/")
    if not OWNER.fullmatch(owner) or (sep and not valid_name(repo)):
        raise ValueError("expected OWNER or OWNER/REPO")
    return owner, repo or None


def check_scope(expected):
    if (not isinstance(expected, dict) or not expected
            or not all(valid_name(k) and valid_id(v) for k, v in expected.items())
            or len(set(expected.values())) != len(expected)
            or len({k.lower() for k in expected}) != len(expected)):
        raise ValueError("invalid public name/ID bindings")


def discover(client, owner, repo=None, *, expected=None, exact=False):
    """Yield only verified identities. A configured subset never expands by discovery."""
    if not OWNER.fullmatch(owner) or (repo is not None and not valid_name(repo)):
        raise ValueError("invalid target")
    if expected is not None:
        check_scope(expected)
        if repo is not None:
            raise ValueError("choose a repository or a reviewed scope")
    rows, names, issues = {}, set(), set()
    owner_id = None
    seen_pages = set()

    def admit(item, requested=None):
        nonlocal owner_id
        try:
            name, rid, user = item["name"], item["id"], item["owner"]
            branch = item["default_branch"]
            if (item["private"] is not False or item["visibility"] != "public"
                    or user["login"].lower() != owner.lower() or not valid_id(user["id"])
                    or not valid_id(rid) or not valid_name(name)
                    or type(item["archived"]) is not bool or not isinstance(branch, str)
                    or not branch or branch in (".", "..")):
                raise ValueError
            if ((requested and requested.lower() != name.lower())
                    or (owner_id is not None and owner_id != user["id"])
                    or (expected is not None and expected.get(name) != rid)
                    or name.lower() in names or rid in rows):
                issues.add("identity")
                return
            owner_id = user["id"]
            names.add(name.lower())
            rows[rid] = dict(name=name, id=rid, archived=item["archived"], branch=branch)
        except (KeyError, TypeError, AttributeError, ValueError):
            issues.add("incomplete")

    if repo is not None or (expected is not None and not exact):
        for name in ([repo] if repo else expected):
            try:
                item, _ = client.get(f"/repos/{owner}/{name}")
                admit(item, name)
            except Unavailable as exc:
                issues.add(exc.reason)
                if exc.reason in ("budget", "rate_limit"):
                    break
    else:
        page = 1
        while True:
            try:
                items, _ = client.get(f"/users/{owner}/repos?type=owner&per_page=100&page={page}")
            except Unavailable as exc:
                issues.add(exc.reason)
                break
            if not isinstance(items, list) or len(items) > 100:
                issues.add("incomplete")
                break
            fingerprint = digest(items)
            if fingerprint in seen_pages:
                issues.update(("identity", "incomplete"))
                break
            seen_pages.add(fingerprint)
            before = len(rows)
            for item in items:
                admit(item)
            if len(items) < 100:
                break
            if len(rows) == before and expected is None:
                issues.add("incomplete")
                break
            page += 1
    if expected is not None and set(rows) != set(expected.values()) and not issues:
        issues.add("scope")
    if not rows and not issues:
        issues.add("empty")
    return list(rows.values()), issues


def verdicts(gates, foundation):
    """Combine independent, reviewed inputs. Never infer release eligibility from a product."""
    if (set(gates) != set(GATES) or set(foundation) != set(FOUNDATION)
            or not set(gates.values()) <= {"PASS", "WARN", "FAIL", "UNKNOWN", "BLOCKED"}
            or not set(foundation.values()) <= {"PASS", "FAIL", "UNKNOWN", "BLOCKED"}):
        raise ValueError("incomplete gate model")
    portfolio, release = set(gates.values()), set(foundation.values())
    return {
        "assurance": ("BLOCKED" if portfolio & {"FAIL", "BLOCKED"} else
                      "UNKNOWN" if "UNKNOWN" in portfolio else
                      "ACCEPTED_WITH_WARNINGS" if "WARN" in portfolio else "ACCEPTED"),
        "release_eligibility": ("BLOCKED" if release & {"FAIL", "BLOCKED"} else
                                "ELIGIBLE" if release == {"PASS"} else "UNKNOWN"),
    }


def release_status(foundation, empiricism):
    """Resolve pre-publication eligibility and channel confirmation separately."""
    allowed = {"PASS", "FAIL", "BLOCKED", "UNKNOWN"}
    for group, required in ((foundation, FOUNDATION), (empiricism, EMPIRICISM)):
        if not isinstance(group, dict) or group.keys() != set(required) or not set(group.values()) <= allowed:
            raise ValueError("incomplete product evidence")
    statuses = list(foundation.values()) + [empiricism[k] for k in EMPIRICISM[:-2]]
    eligible = all(s == "PASS" for s in statuses)
    channels = {"github": empiricism["E09"], "pypi": empiricism["E10"]}
    return dict(candidate="ELIGIBLE" if eligible else "BLOCKED", **channels,
                distribution="VERIFIED" if eligible and set(channels.values()) == {"PASS"} else "BLOCKED")


def _external(blockers, ids, observed):
    if not isinstance(blockers, list):
        raise ValueError("expected external blocker list")
    gates = dict.fromkeys(GATES, "UNKNOWN")
    collected, current = instant(observed), now()
    for item in blockers:
        if (not isinstance(item, dict)
                or set(item) != {"repository_id", "gate", "advisory", "observed_at", "run_id"}
                or not valid_id(item["repository_id"]) or item["repository_id"] not in ids
                or not valid_id(item["run_id"]) or item["gate"] not in GATES
                or not re.fullmatch(r"GHSA(?:-[a-z0-9]{4}){3}", item["advisory"])
                or not current - TTL < instant(item["observed_at"]) <= collected):
            raise ValueError("stale, invalid or unbound external blocker")
        gates[item["gate"]] = "BLOCKED"
    return gates


def _health(profile, archived, protected, reason):
    if reason in PROBLEMS:
        return "RESTRICTED" if reason == "restricted" else "UNKNOWN"
    if (profile == "archived" and not archived) or (profile in PROTECTED and archived):
        return "FAIL"
    if profile in PROTECTED and not protected:
        return "FAIL"
    return "PASS"


def _head(client, owner, item, profile, inputs, previous):
    branch = item.pop("branch")
    path = f"/repos/{owner}/{item['name']}"
    binding = digest([inputs, item, branch, profile])
    old = previous.get(item["id"], {})
    tag = old.get("etag") if old.get("binding") == binding else None
    sha, protected, reason = None, None, "observed"
    try:
        head, tag = client.get(path + "/branches/" + quote(branch, safe=""), tag)
        if head is UNCHANGED:
            sha, protected = old["sha"], old["protected"]
        else:
            if (head["name"] != branch or type(head["protected"]) is not bool
                    or not SHA.fullmatch(head["commit"]["sha"])):
                raise Unavailable("incomplete")
            sha, protected = head["commit"]["sha"], head["protected"]
    except Unavailable as exc:
        reason = exc.reason
    except (KeyError, TypeError, UnicodeError):
        reason = "incomplete"
    status = _health(profile, item["archived"], protected, reason)
    return dict(item, source=API + path, sha=sha, protected=protected, profile=profile,
                etag=tag if sha else None, binding=binding, status=status, reason=reason)


def telemetry(client, counters, start):
    attempts, hits, conditional, retries = (a - b for a, b in zip(client.counters(), counters))
    return dict(requests=attempts, reused=hits, conditional=conditional, retries=retries,
                elapsed_ms=(time.monotonic_ns() - start) // 1_000_000,
                cache_hit_pct=round(100 * hits / conditional, 2) if conditional else None)


def _summarize(data):
    rows, issues = data["repositories"], data["issues"]
    states = {r["status"] for r in rows}
    verified = sum(r["sha"] is not None for r in rows)
    total = data["coverage"]["total"]
    complete = not issues and 0 < verified == total
    gates = _external(data["blockers"], {r["id"] for r in rows}, data["observed_at"])
    decisions = verdicts(gates, dict.fromkeys(FOUNDATION, "UNKNOWN"))
    blocked = decisions["assurance"] == "BLOCKED" or "FAIL" in states or bool(
        set(issues) & {"identity", "scope", "redirect"})
    return dict(
        status="BLOCKED" if blocked else "RESTRICTED" if "restricted" in issues else
               "PASS" if complete else "PARTIAL",
        governance="PASS" if complete else "DEGRADED",
        coverage=dict(verified=verified, total=total, complete=complete),
        gates=gates, external_blockers="EXTERNAL_BLOCKER" if data["blockers"] else "UNKNOWN",
        pgi=(measure_v01(rows, complete, issues) if data["schema"] == 1 else
             measure(rows, complete, issues, eligible=data["conditional"], reused=data["reused"])),
        **decisions,
    )


def audit(client, owner, repo=None, *, expected=None, exact=False, profiles=None,
          contract=None, blockers=None, cache=None, workers=1):
    if type(workers) is not int or not 1 <= workers <= 4:
        raise ValueError("choose 1 to 4 workers")
    start, counters = time.monotonic_ns(), client.counters()
    profiles = {} if profiles is None else profiles
    if (not isinstance(profiles, dict)
            or (profiles.keys() - (set(expected) if expected else {repo}))
            or not set(profiles.values()) <= PROFILES):
        raise ValueError("invalid admission profile or scope")
    if contract and profiles.get(repo) != contract["profile"]:
        raise ValueError("conflicting profiles")
    rows, issues = discover(client, owner, repo, expected=expected, exact=exact)
    previous = {}
    if cache and not issues:
        try:
            old = verify_snapshot(cache) if isinstance(cache, dict) else load_snapshot(cache)
            if old["owner"] == owner and old["policy"] == POLICY and old["coverage"]["complete"]:
                previous = {r["id"]: r for r in old["repositories"]}
        except (ValueError, OSError):
            pass  # Invalid or expired evidence never prevents a fresh read.
    inputs = digest([owner, expected, exact, profiles, contract, POLICY, __version__,
                     platform.python_version(), sys.platform, client.budget])

    def observe(row):
        return _head(client, owner, row, profiles.get(repo or row["name"], "public"), inputs, previous)

    if workers == 1 or len(rows) < 2:
        records = list(map(observe, rows))
    else:
        # Bound both the number in flight and the executor queue. Keep discovery order.
        records = []
        with ThreadPoolExecutor(max_workers=workers) as pool:
            for start_index in range(0, len(rows), workers):
                records.extend(pool.map(observe, rows[start_index:start_index + workers]))
    issues.update(r["reason"] for r in records if r["reason"] in PROBLEMS)
    data = dict(
        schema=2, policy=POLICY, owner=owner, observed_at=now().strftime("%Y-%m-%dT%H:%M:%SZ"),
        **telemetry(client, counters, start), budget=client.budget, inputs=inputs,
        repositories=records, issues=sorted(issues), blockers=[] if blockers is None else blockers,
        coverage={"total": len(expected) if expected else 1 if repo else len(rows)},
    )
    data.update(_summarize(data))
    return dict(data, digest=digest(data))


def _validate(row, owner):
    if (not isinstance(row, dict) or set(row) != {"name", "id", "archived", "source", "sha", "protected", "profile",
                     "etag", "binding", "status", "reason"}
            or not valid_name(row["name"]) or not valid_id(row["id"])
            or type(row["archived"]) is not bool or row["profile"] not in PROFILES
            or row["source"] != f"{API}/repos/{owner}/{row['name']}"
            or not HEX.fullmatch(row["binding"])
            or row["reason"] not in PROBLEMS | {"observed"}
            or row["status"] != _health(row["profile"], row["archived"], row["protected"], row["reason"])):
        raise ValueError
    if row["reason"] == "observed":
        if (not SHA.fullmatch(row["sha"]) or type(row["protected"]) is not bool
                or (row["etag"] is not None and not ETAG.fullmatch(row["etag"]))):
            raise ValueError
    elif any(row[k] is not None for k in ("sha", "protected", "etag")):
        raise ValueError


def load_snapshot(path: Path):
    """Strict allowlist and recomputation before any local evidence enters a viewer.

    SHA-256 detects accidental damage. It does not authenticate an untrusted producer.
    """
    return verify_snapshot(read_json(path))


def verify_snapshot(value):
    """Recompute all summaries from a parsed document without mutating the caller."""
    if not isinstance(value, dict):
        raise ValueError("invalid snapshot")
    data = value.copy()
    try:
        stamp = data.pop("digest")
        if digest(data) != stamp:
            raise ValueError
        rows, owner, total = data["repositories"], data["owner"], data["coverage"]["total"]
        extra = set()
        if data["schema"] == 2:
            extra = {"conditional", "retries", "elapsed_ms", "cache_hit_pct"}
            conditional = data["conditional"]
            if (any(type(data[k]) is not int or data[k] < 0 for k in extra - {"cache_hit_pct"})
                    or not data["reused"] <= conditional <= data["requests"]
                    or data["reused"] > len(rows) or data["retries"] > data["requests"] // 2
                    or digest(data["cache_hit_pct"]) != digest(
                        round(100 * data["reused"] / conditional, 2) if conditional else None)):
                raise ValueError
        if (type(data["schema"]) is not int or (data["schema"], data["policy"]) not in
                ((1, LEGACY), (2, POLICY)) or not OWNER.fullmatch(owner)
                or not HEX.fullmatch(data["inputs"]) or not isinstance(rows, list)
                or not isinstance(data["issues"], list)
                or not set(data["issues"]) <= PROBLEMS | {"empty"}
                or type(total) is not int or total < len(rows)
                or not all(type(data[k]) is int for k in ("reused", "budget", "requests"))
                or data["budget"] < 1 or not 0 <= data["reused"] <= data["requests"] <= data["budget"] <= 10_000
                or not timedelta() <= now() - instant(data["observed_at"]) < TTL):
            raise ValueError
        for row in rows:
            _validate(row, owner)
            if row["reason"] != "observed" and row["reason"] not in data["issues"]:
                raise ValueError
        if len({r["id"] for r in rows}) != len(rows) or len({r["name"].lower() for r in rows}) != len(rows):
            raise ValueError
        summary = _summarize(data)
        if (set(data) != {"schema", "owner", "observed_at", "requests", "reused", "budget",
                          "inputs", "policy", "repositories", "issues", "blockers"} | summary.keys() | extra
                or any(digest(data[k]) != digest(v) for k, v in summary.items())):
            raise ValueError
    except (KeyError, AttributeError, ValueError, TypeError, RecursionError):
        raise ValueError("invalid or expired public audit") from None
    return dict(data, digest=stamp)
