"""Assurance IV. Policy over verified facts. No tag, label or cached decision grants trust."""
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import re

VERSION = "iv.1"
ACTIVE = {"download", "source", "license", "notices", "components", "security", "function"}
RELEASE = ACTIVE | {"manifest", "provenance", "inputs", "signed_subject"}
KINDS = set("Repository Release Artifact ArtifactDigest BuildProvenance SignatureVerification SBOM "
            "Dependency LicenseEvidence SecurityFinding DeploymentReceipt SourceBinding RiskDisposition "
            "EvidenceRecord PolicyDecision AcceptanceResult".split())


def fingerprint(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def instant(value):
    t = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if not t.tzinfo:
        raise ValueError("timestamp lacks zone")
    return t.astimezone(timezone.utc)


def migrate(asset_id, row, rid):
    """Read an Assurance III receipt without treating a file inventory as component coverage."""
    digest = row["verifiedDigest"]
    if not re.fullmatch("[a-f0-9]{64}", digest) or not re.fullmatch("[a-f0-9]{40}", row["commit"]):
        raise ValueError("invalid binding")
    if not all(type(n) is int and n > 0 for n in (rid, row["release"], int(asset_id))):
        raise ValueError("invalid ID")
    checks = row["checksums"]
    declared = ("NOT_FOUND" if not checks else "MATCH" if
                all(item[1] == digest for item in checks) else "CONFLICT")
    if declared != row["publisher"] or any((h == digest) != ok for _, h, ok in checks):
        raise ValueError("conflicting receipt")
    return dict(version=1, id=f"artifact:{rid}:{asset_id}", repository=rid,
                release=row["release"], name=row["name"], tag=row["tag"], size=row["size"],
                commit=row["commit"], sha256=digest, publisher=declared, hold=row["hold"])


def graph_index(nodes):
    """Index in both directions. Private material must use its own graph and store."""
    index, reverse = {}, defaultdict(set)
    for node in nodes:
        key = node["id"]
        if (not key or key in index or node["version"] != 1 or node["type"] not in KINDS
                or node["visibility"] != "PUBLIC" or not isinstance(node["links"], list)):
            raise ValueError("invalid public node")
        index[key] = node
        for target in node["links"]:
            reverse[target].add(key)
    if reverse.keys() - index.keys():
        raise ValueError("dangling reference")
    return index, reverse


def plan(before, after, now, full=False):
    """Changes propagate through the union, including removed edges and cyclic input graphs."""
    reasons, downstream = defaultdict(set), defaultdict(set)
    for key in before.keys() | after.keys():
        for source in (before, after):
            for parent in source.get(key, {}).get("inputs", []):
                downstream[parent].add(key)
                if key in after and parent not in after and parent in after[key].get("inputs", []):
                    reasons[key].add("missing input")
        if key not in after:
            reasons[key].add("removed")
        elif key not in before:
            reasons[key].add("new")
        else:
            for field in before[key].keys() | after[key].keys():
                if before[key].get(field) != after[key].get(field):
                    reasons[key].add(field)
        if key in after:
            if full:
                reasons[key].add("calibration")
            if not after[key].get("expires") or instant(after[key]["expires"]) <= now:
                reasons[key].add("stale")
    queue = deque(reasons)
    while queue:
        for key in downstream[queue.popleft()]:
            if key not in reasons:
                queue.append(key)
            reasons[key].add("upstream")
    return {k: sorted(reasons[k]) for k in sorted(reasons)}


def decide(asset, facts, now, *, active, new_release, deployed=False):
    """Facts come only from verifier adapters, never a user-supplied policy override."""
    needs = set(RELEASE if new_release else ACTIVE if active else {"download", "disposition"})
    if deployed:
        needs.update({"deployment", "readback"})
    if asset["name"].lower().endswith((".exe", ".msi", ".apk", ".deb")) and (active or new_release):
        needs.update({"install", "upgrade", "uninstall", "signature_status"})
    failed, passed, stale = set(), set(), set()
    if asset["publisher"] == "CONFLICT" or asset["hold"]:
        failed.add("publisher" if asset["publisher"] == "CONFLICT" else "quarantine")
    for fact in facts:
        rule = fact["rule"]
        if fact["subject"] != fingerprint(asset) or not fact.get("source") or not fact.get("verifier"):
            failed.add("binding")
            continue
        if fact["result"] != "VERIFIED":
            failed.add(rule)
            continue
        start, end = instant(fact["collected"]), instant(fact["expires"])
        ttl = timedelta(days=1 if rule in {"security", "readback", "deployment"} else 30)
        if not start <= now < min(end, start + ttl):
            stale.add(rule)
            continue
        passed.add(rule)
    missing = needs - passed
    status = ("BLOCKED" if failed else "STALE" if stale else "UNKNOWN" if missing == needs
              else "DEGRADED" if missing else "HEALTHY")
    tier = "LEGACY"
    if status == "HEALTHY":
        if new_release:
            tier = "TRUSTED_RELEASE"
        elif active:
            tier = "VERIFIED_ACTIVE"
    return dict(policy=VERSION, id=asset["id"], tier=tier, status=status, active=active,
                required=sorted(needs), failures=sorted(failed), stale=sorted(stale),
                missing=sorted(missing), verified=sorted(passed - failed - stale))
