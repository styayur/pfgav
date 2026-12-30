# SPDX-License-Identifier: AGPL-3.0-only
"""Local, read-only evidence for a single observed Git head. No ref updates."""

import re
import subprocess

from . import core
from .editorial import HANDOFF, LOCAL, SENSITIVE

CONVENTIONAL = re.compile(r"^(feat|fix|refactor|perf|docs|test|build|ci|chore|revert)(\([^()\n]+\))?!?: (?=\S)")
VAGUE = re.compile(r"(?i)(?:update|fix(?: again)?|test|final(?: fix)?|wip|temporary|更新|修复|测试|完成)[.! ]*")
TRAILERS = re.compile(r"(?im)^(?:co-authored-by|signed-off-by|reviewed-by|ack(?:ed)?-by|copyright):[^\n]*")
FIELDS = {"head", "fork", "published", "integrated", "protected", "mapping", "titles",
          "releases", "deployment", "expected_trailers", "limit"}


def _oid(value):
    if not isinstance(value, str) or not core.SHA.fullmatch(value):
        raise ValueError("expected full object id")
    return value


def _commit(raw):
    header, sep, body = raw.partition(b"\n\n")
    if not sep or not header.startswith(b"tree "):
        raise ValueError("not a commit")
    message = body.decode("utf8", "replace")
    return dict(tree=_oid(header.splitlines()[0].split()[1].decode()),
                parents=re.findall(r"(?m)^parent ([0-9a-f]{40})$", header.decode("utf8", "replace")),
                author=next(line for line in header.splitlines() if line.startswith(b"author ")),
                signed=b"\ngpgsig " in header or b"\ngpgsig-sha256 " in header,
                trailers=TRAILERS.findall(message), message=message)


def _commits(repo, oids, git):
    # Ask for sizes before reading bodies. A partial clone must stay offline.
    for start in range(0, len(oids), 128):
        batch = oids[start:start + 128]
        query = "".join(oid + "\n" for oid in batch).encode()
        sizes = git(repo, ["cat-file", "--batch-check"], query).splitlines()
        if len(sizes) != len(batch):
            raise ValueError("missing size")
        for oid, header in zip(batch, sizes):
            fields = header.split()
            if (len(fields) != 3 or fields[0].decode() != oid or fields[1] != b"commit"
                    or int(fields[2]) > 128 * 1024):
                raise ValueError("missing or oversized commit")
        raw = git(repo, ["cat-file", "--batch"], query)
        i = 0
        for oid, header in zip(batch, sizes):
            end = raw.index(b"\n", i)
            if raw[i:end] != header:
                raise ValueError("object changed")
            i = end + 1 + int(header.split()[2])
            if raw[i:i+1] != b"\n":
                raise ValueError("short commit")
            yield oid, _commit(raw[end+1:i])
            i += 1


def _mapping(repo, records, mapping, protected, git):
    """Check a full old-to-new map. Each squash must be one uninterrupted chain."""
    if not isinstance(mapping, dict) or set(mapping) != set(records):
        return False
    groups = {}
    for oid in records:  # Git topological order, newest first
        target = _oid(mapping[oid])
        if oid in protected and target != oid:
            return False
        groups.setdefault(target, []).append(oid)
    changed = [new for new, group in groups.items() if group != [new]]
    if any(new in records for new in changed):
        return False
    after = dict(_commits(repo, changed, git))
    for new, olds in groups.items():
        final = after.get(new) or records[new]
        first = records[olds[-1]]
        if (final["tree"] != records[olds[0]]["tree"]
                or final["parents"] != [mapping[p] for p in first["parents"]]
                or (len(olds) == 1 and first["author"] != final["author"])):
            return False
        if len(olds) > 1:
            identity = final["author"].rsplit(b" ", 2)[0]
            for index, old in enumerate(olds):
                row = records[old]
                if (len(row["parents"]) > 1 or identity != row["author"].rsplit(b" ", 2)[0]
                        or (index + 1 < len(olds) and row["parents"] != [olds[index + 1]])):
                    return False
        if sorted(final["trailers"]) != sorted(t for old in olds for t in records[old]["trailers"]):
            return False
    return True


def examine(repo, head, evidence, git):
    """Review messages and supplied claims. Never authorize a rewrite or deployment."""
    if not isinstance(evidence, dict) or set(evidence) - FIELDS or _oid(evidence.get("head")) != head:
        raise ValueError("unbound review inputs")
    limit = evidence.get("limit", 25000)
    if type(limit) is not int or not 1 <= limit <= 50000:
        raise ValueError("invalid commit limit")
    for key in ("fork", "published", "integrated"):
        if key in evidence and type(evidence[key]) is not bool:
            raise ValueError("invalid project flag")
    for key in ("protected", "titles", "releases", "expected_trailers"):
        if not isinstance(evidence.get(key, []), list):
            raise ValueError("invalid review list")
    queue = []

    def add(kind, key, severity="WARNING"):
        queue.append(dict(rule=kind, severity=severity, locator=core.digest([head, kind, key])))

    def review_text(kind, key, text):
        if not isinstance(text, str):
            raise ValueError("invalid text")
        title = text.split("\n", 1)[0].strip()
        if SENSITIVE.search(text):
            add("sensitive", key, "ERROR")
        if LOCAL.search(text):
            add("local-path", key)
        if HANDOFF.search(text):
            add("handoff", key)
        if not title or VAGUE.fullmatch(CONVENTIONAL.sub("", title)):
            add(kind + "-summary", key)
        elif kind != "release" and (len(title) > 72 or not CONVENTIONAL.match(title)):
            add(kind + "-style", key, "INFO")

    for field, kind in (("titles", "pr"), ("releases", "release")):
        for i, text in enumerate(evidence.get(field, [])):
            review_text(kind, [kind, i], text)
            if kind == "release":
                add("release-semantic-review", i, "INFO")
    deployment = "NOT_SUPPLIED"
    if "deployment" in evidence:
        d = evidence["deployment"]
        if (not isinstance(d, dict) or set(d) != {"sha", "run_id", "functional"}
                or not core.valid_id(d["run_id"]) or type(d["functional"]) is not bool):
            raise ValueError("invalid deployment")
        deployment = "REPORTED" if _oid(d["sha"]) == head and d["functional"] else "UNVERIFIED"
        if deployment == "UNVERIFIED":
            add("deployment", head)
    records, anchors = {}, set(map(_oid, evidence.get("protected", [])))
    mapping = "NOT_SUPPLIED"
    complete = False
    try:
        shallow = git(repo, ["rev-parse", "--is-shallow-repository"]).strip() != b"false"
        ids = git(repo, ["rev-list", "--topo-order", f"--max-count={limit+1}", head]).decode().splitlines()
        if not ids or ids[0] != head:
            raise ValueError("missing head")
        records.update(_commits(repo, [_oid(oid) for oid in ids[:limit]], git))
        complete = not shallow and len(ids) <= limit and all(
            p in records for row in records.values() for p in row["parents"])
    except (ValueError, OSError, subprocess.SubprocessError, StopIteration):
        complete = False
    if not complete:
        add("incomplete-history", head)
    for oid, row in records.items():
        review_text("commit", oid, row["message"])
        if row["signed"] or len(row["parents"]) > 1 or row["trailers"]:
            anchors.add(oid)
    if anchors - records.keys():
        add("protected-unreachable", head, "ERROR" if complete else "WARNING")
    for required in evidence.get("expected_trailers", []):
        if (not isinstance(required, str) or not TRAILERS.fullmatch(required)
                or not required.split(":", 1)[1].strip()):
            raise ValueError("invalid trailer")
        if head not in records or required not in records[head]["trailers"]:
            add("missing-attribution", required, "ERROR")
    authors = {r["author"].rsplit(b" ", 2)[0] for r in records.values()}
    level = ("H4" if evidence.get("fork") else
             "H3" if not complete or anchors or len(authors) > 1 or evidence.get("integrated") else
             "H2" if evidence.get("published") else "H1")
    if level == "H4" or len(authors) > 1 or evidence.get("integrated") or (
            evidence.get("published") and not evidence.get("protected")):
        anchors.add(head)
    protected = set(anchors)
    for oid, row in records.items():
        if oid in protected:
            protected.update(row["parents"])
    if "mapping" in evidence:
        try:
            valid = complete and not (anchors - records.keys()) and _mapping(
                repo, records, evidence["mapping"], protected, git)
        except (ValueError, OSError, subprocess.SubprocessError, StopIteration):
            valid = False
        mapping = "CONSISTENT" if valid else "INVALID"
        if not valid:
            add("mapping", head, "ERROR")
    return dict(coverage="COMPLETE_FOR_HEAD" if complete else "PARTIAL", commits=len(records),
                risk=level, protected=len(protected & records.keys()), mapping=mapping,
                review_candidates=len(records.keys() - protected) if complete else 0,
                deployment=deployment, queue=queue,
                errors=sum(row["severity"] == "ERROR" for row in queue))
