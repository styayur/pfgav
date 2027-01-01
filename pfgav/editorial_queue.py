# SPDX-License-Identifier: AGPL-3.0-only
"""Private review receipts. A scanner cannot attest to reading a document."""

from collections import Counter
from . import core

DECISIONS = {"KEEP", "COPYEDIT", "RESTRUCTURE", "CORRECTION", "HISTORICAL_NOTICE", "PROTECTED"}
FIELDS = {"purpose", "audience", "summary", "facts", "reason", "change", "verification"}


def load(plan, ids):
    if (not isinstance(plan, dict) or set(plan) - {"projects", "receipts", "shards"}
            or type(plan.get("shards", 1)) is not int or not 1 <= plan.get("shards", 1) <= 256):
        raise ValueError("invalid review plan")
    projects = plan.get("projects", {})
    if not isinstance(projects, dict) or set(projects) - {str(i) for i in ids}:
        raise ValueError("invalid project scope")
    for project in projects.values():
        if (not isinstance(project, dict) or set(project) - {"releases", "modules"}
                or not isinstance(project.get("modules", {}), dict)
                or not isinstance(project.get("releases", []), list)):
            raise ValueError("invalid review project")
        seen = set()
        for item in project.get("releases", []):
            if (not isinstance(item, dict) or set(item) != {"id", "tag", "body"}
                    or not core.valid_id(item["id"]) or item["id"] in seen
                    or not isinstance(item["tag"], str) or not item["tag"].strip()
                    or not isinstance(item["body"], str)):
                raise ValueError("invalid release")
            seen.add(item["id"])
    receipts = plan.get("receipts", {})
    if not isinstance(receipts, dict):
        raise ValueError("invalid receipts")
    for key, receipt in receipts.items():
        if (not core.HEX.fullmatch(key) or not isinstance(receipt, dict)
                or set(receipt) != FIELDS | {"decision"} or receipt["decision"] not in DECISIONS
                or not all(isinstance(receipt[k], str) and receipt[k].strip() for k in FIELDS)):
            raise ValueError("incomplete review")
    return projects, receipts, plan.get("shards", 1)


def items(row, docs, project, receipts, shards):
    from .editorial import PROSE, PROTECTED
    rid = row["id"]

    def entry(kind, identity, content, context, protected=False):
        locator = core.digest([rid, identity])
        digest = core.digest(content)
        key = core.digest([kind, rid, locator, digest, context])
        receipt = receipts.get(key)
        return dict(key=key, kind=kind, locator=locator, content=digest,
                    shard=int(locator[:8], 16) % shards, protected_hint=protected,
                    decision=receipt["decision"] if receipt else "PENDING",
                    receipt=core.digest(receipt) if receipt else None)

    for path, text in sorted(docs.items()):
        if PROSE.search(path):
            yield entry("document", path, text, [row["sha"], docs.blobs[path]],
                        bool(PROTECTED.search(path)))
    for release in project.get("releases", []):
        yield entry("release", release["id"], release["body"], release["tag"])


def coverage(rows, receipts):
    keys = {entry["key"] for entry in rows}
    counts = Counter(entry["kind"] for entry in rows)
    pending = Counter(entry["kind"] for entry in rows if entry["decision"] == "PENDING")
    return dict(total=dict(counts), pending=dict(pending), reviewed=len(keys & receipts.keys()),
                unmatched=sorted(receipts.keys() - keys),
                distinct_contents=len({entry["content"] for entry in rows}))
