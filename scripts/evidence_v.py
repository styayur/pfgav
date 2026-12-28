"""Typed public evidence envelopes and separate operational and historical decisions."""
import hashlib
from datetime import timedelta
from pathlib import Path
import os
import re
import tempfile

from trust import fingerprint, instant

KINDS = set("""Repository Commit Workflow WorkflowRun Release Artifact ArtifactDigest ArtifactManifest
Component License Attestation Deployment SecurityFinding AutomationFinding HistoricalRisk
EvidenceReceipt PolicyDecision""".split())
STATES = set("VERIFIED FAILED BLOCKED UNKNOWN NOT_APPLICABLE EXPIRED HISTORICAL QUARANTINED".split())
RISKS = set("""ACTIVE_RISK CONTAINED_RISK QUARANTINED RESOLVED UNRECOVERABLE_EVIDENCE
EXTERNAL_AUTHORIZATION_REQUIRED""".split())


def node(kind, key, value, source, collected, links=(), *, validity=30):
    if kind not in KINDS or not key or not source or not 0 < validity <= 30:
        raise ValueError("identity or source")
    return dict(version=2, id=kind + ":" + str(key), type=kind, visibility="PUBLIC",
                collected=collected, expires=(instant(collected) + timedelta(days=validity)).isoformat(),
                source=source, inputs=sorted(set(links)), digest=fingerprint(value), value=value)


def index(rows):
    rows = list(rows)
    graph = {}
    for row in rows:
        key = row["id"]
        if (key in graph or row["version"] != 2 or row["visibility"] != "PUBLIC"
                or row["type"] not in KINDS or not key.startswith(row["type"] + ":")
                or not row["source"] or not isinstance(row["inputs"], list)
                or instant(row["collected"]) >= instant(row["expires"])
                or fingerprint(row["value"]) != row["digest"]):
            raise ValueError("invalid evidence")
        graph[key] = row
    if any(set(row["inputs"]) - graph.keys() for row in rows):
        raise ValueError("dangling reference")
    return graph


def decision(subject, required, facts, as_of):
    if not required or subject["digest"] != fingerprint(subject["value"]):
        raise ValueError("empty policy")
    if len({f["id"] for f in facts}) != len(facts):
        raise ValueError("duplicate receipts")
    trace = {}
    for rule in sorted(required):
        rows = [x for x in facts if x["value"]["rule"] == rule]
        state = "UNKNOWN"
        if instant(subject["collected"]) > as_of:
            state = "FAILED"
        elif instant(subject["expires"]) <= as_of:
            state = "EXPIRED"
        elif rows:
            state = "VERIFIED"
            for row in rows:
                f = row["value"]
                if (row["type"] != "EvidenceReceipt" or fingerprint(f) != row["digest"]
                        or not row["source"] or row["visibility"] != "PUBLIC" or f["state"] not in STATES
                        or f["binding"] != subject["digest"] or subject["id"] not in row["inputs"]
                        or f["state"] == "FAILED" or instant(row["collected"]) > as_of):
                    state = "FAILED"
                    break
                if instant(row["expires"]) <= as_of:
                    state = "EXPIRED"
                elif f["state"] != "VERIFIED":
                    state = f["state"] if f["state"] != "NOT_APPLICABLE" else "BLOCKED"
        trace[rule] = dict(state=state, evidence=sorted(x["id"] for x in rows))
    outcomes = {x["state"] for x in trace.values()}
    result = next(x for x in ("FAILED", "QUARANTINED", "BLOCKED", "EXPIRED", "UNKNOWN",
                              "HISTORICAL", "VERIFIED") if x in outcomes)
    return dict(subject=subject["id"], policy="v.1", state=result, rules=trace)


def transition(prior, state, evidence, graph, as_of):
    if state not in RISKS or not evidence:
        raise ValueError("unsubstantiated transition")
    for key in evidence:
        row = graph[key]
        if (row["type"] != "EvidenceReceipt" or prior["id"] not in row["inputs"]
                or row["value"].get("binding") != prior["digest"]
                or row["value"].get("rule") != "risk:" + state
                or row["value"].get("state") != "VERIFIED"
                or not instant(row["collected"]) <= as_of < instant(row["expires"])):
            raise ValueError("invalid transition evidence")
    return dict(previous=prior["digest"], state=state, evidence=sorted(evidence),
                recorded=as_of.isoformat(), original=prior["id"])


def cas(root, source, expected):
    """Commit one verified immutable blob. Caller supplies the trusted external digest."""
    if not re.fullmatch("[0-9a-f]{64}", expected):
        raise ValueError("untrusted key")
    folder = Path(root) / expected[:2]
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / expected
    if folder.is_symlink() or target.is_symlink():
        raise ValueError("unexpected link")
    if target.is_file():
        with target.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() == expected:
                return target, True
    with tempfile.NamedTemporaryFile(dir=folder, delete=False) as out:
        tmp = Path(out.name)
    try:
        h = hashlib.sha256()
        with tmp.open("wb") as out:
            while block := source.read(1024**2):
                h.update(block)
                out.write(block)
            out.flush()
            os.fsync(out.fileno())
        if h.hexdigest() != expected:
            raise ValueError("cache digest")
        os.replace(tmp, target)
        return target, False
    finally:
        tmp.unlink(missing_ok=True)
