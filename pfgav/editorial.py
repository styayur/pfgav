# SPDX-License-Identifier: AGPL-3.0-only
"""Offline review of the exact Git objects in a verified public PFGAV snapshot."""

from datetime import date
import os
from pathlib import Path
import posixpath
import re
import subprocess
from urllib.parse import unquote

from . import core

SCHEMA = "pfgav-editorial/1"
RULES = "editorial-1"
LIMIT = 2_000_000
PROSE = re.compile(r"\.(?:md|mdx|rst|txt|html?)$", re.I)
SOURCE = re.compile(r"\.(?:[cm]?[jt]sx?|css|vue|svelte|json|[ym]ml|toml|py|rs|go|ps1|sh|cs|po)$", re.I)
PROTECTED = re.compile(r"(^|/)(vendor|third[-_]party|node_modules|generated|fixtures?|snapshots?|"
                       r"datasets?|evidence|dist|build|_posts|quotes)(/|$)", re.I)
MARK = re.compile(r"^(?:`{3,}|~{3,})")
LINK = re.compile(r"!?\[[^]\n]{0,512}\]\(([^()\s]+)\)")
VERSION = re.compile(r"^(?:current (?:release|version)|当前(?:发行)?版本)\s*[:：]\s*`?v?([0-9][\w.+-]*)", re.I)
SENSITIVE = re.compile(r"(?:\bgh[pousr]_[A-Za-z0-9]{36}\b|\bgithub_pat_[\w]{50,255}\b|"
                       r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----\s+[a-zA-Z0-9+/]{32})")
LOCAL = re.compile(r"(?:[A-Za-z]:[/\\]+(?:users|github|workspace)[/\\]+|/(?:home|Users)/)[^/\s\\]+[/\\]", re.I)
HANDOFF = re.compile(r"本轮施工|已按最新授权|等待用户确认|下一轮继续|上一轮对话|as an AI language model", re.I)
STYLE = re.compile(r"赋能|全链路闭环|\b(?:revolutionary|world-class|cutting-edge)\b", re.I)
CHANNEL = re.compile(r"^https://github[.]com/[^/]+/[^/]+/releases/(?:latest|tag/[^/#?]+)$")
ENTRY = re.compile(r"readme(?:[._-](?:en|zh(?:-cn)?))?\.md$", re.I)


def _git(repo, args, payload=None):
    # No checkout, filters, arbitrary revision expressions or lazy network retrieval.
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="", GIT_OPTIONAL_LOCKS="0")
    return subprocess.run(
        ["git", "--no-replace-objects", "-C", str(repo), *args],
        input=payload, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=True,
        timeout=90, env=env,
    ).stdout


def _documents(repo, sha):
    if not core.SHA.fullmatch(sha or "") or not (repo / ".git").exists():
        raise ValueError("snapshot object unavailable")
    tree = _git(repo, ["ls-tree", "-r", "-z", "-l", sha])
    paths, selected, gaps = set(), {}, 0
    groups, batch_bytes, total_bytes = [[]], 0, 0
    for raw in tree.split(b"\0"):
        if not raw:
            continue
        info, name = raw.split(b"\t", 1)
        mode, kind, oid, size = info.split()
        path = name.decode("utf-8")
        paths.add(path)
        if not (PROSE.search(path) or SOURCE.search(path)):
            continue
        if (kind != b"blob" or mode == b"120000" or int(size) > LIMIT
                or len(selected) >= 20_000 or total_bytes + int(size) > 128 * 1024 ** 2):
            gaps += 1
            continue
        selected[path] = oid
        if batch_bytes + int(size) > 16 * 1024 ** 2 or len(groups[-1]) >= 1000:
            groups.append([])
            batch_bytes = 0
        groups[-1].append(path)
        batch_bytes += int(size)
        total_bytes += int(size)
    docs = {}
    for group in groups:
        if not group:
            continue
        raw = _git(repo, ["cat-file", "--batch"], b"".join(selected[p] + b"\n" for p in group))
        i = 0
        for path in group:
            end = raw.index(b"\n", i)
            oid, kind, size = raw[i:end].split()
            if oid != selected[path] or kind != b"blob" or int(size) > LIMIT:
                raise ValueError("object mismatch")
            content = raw[end + 1:end + 1 + int(size)]
            i = end + 2 + int(size)
            if b"\0" in content:
                gaps += 1
                continue
            try:
                docs[path] = content.decode("utf-8-sig")
            except UnicodeDecodeError:
                gaps += 1
    return docs, paths, gaps


def _lines(text):
    fence = ""
    for number, line in enumerate(text.splitlines(), 1):
        match = MARK.match(line.lstrip())
        if match:
            marker = match.group()
            if not fence:
                fence = marker
            elif marker.startswith(fence):
                fence = ""
        elif not fence:
            yield number, re.sub(r"`[^`\n]*`", "", line)


def _anchors(text):
    anchors = set()
    for _, line in _lines(text):
        if re.match(r"^#{1,6} ", line):
            slug = re.sub(r"[^\w -]", "", line.lstrip("# ").strip().lower()).replace(" ", "-")
            anchors.add(slug)
        anchors.update(re.findall(r'\b(?:id|name)=["\x27]([^"\x27]+)', line))
    return anchors


def inspect(rid, docs, paths, policy):
    """Keep file locators and stable issue IDs, never snippets, URL targets or paths."""
    records, facts, anchors = {}, {}, {}
    dirs = {posixpath.dirname(p) for p in paths}
    for path in paths:
        parent = posixpath.dirname(path)
        while parent:
            dirs.add(parent)
            parent = posixpath.dirname(parent)

    def add(rule, level, line, identity):
        key = core.digest([rid, path, rule, identity])
        records.setdefault(key, dict(id=key, locator=core.digest([rid, path]), line=line,
                                     rule=rule, severity=level))

    for path, text in sorted(docs.items()):
        for match in SENSITIVE.finditer(text):
            add("sensitive", "ERROR", text.count("\n", 0, match.start()) + 1, match.group())
        if PROTECTED.search(path):
            continue
        for match in LOCAL.finditer(text):
            add("local-path", "WARNING", text.count("\n", 0, match.start()) + 1, match.group())
        if not PROSE.search(path):
            continue
        entry = bool(ENTRY.fullmatch(path))
        versions, downloads = set(), set()
        prior = ""
        original = text.splitlines()
        for num, line in _lines(text):
            clean = line.strip()
            if HANDOFF.search(line):
                add("handoff", "WARNING", num, clean)
            if STYLE.search(line):
                add("style", "INFO", num, clean)
            if clean and len(clean) >= 40 and clean == prior:
                add("duplicate", "WARNING", num, clean)
            if clean:
                prior = clean
            if entry:
                for brand in policy.get("brands", []):
                    for hit in re.finditer(r"(?<!\w)" + re.escape(brand) + r"(?!\w)",
                                           re.sub(r"\]\([^)]+\)", "]", line), re.I):
                        if hit.group() != brand:
                            add("brand", "INFO", num, hit.group())
                # Check explicit declarations only. Historical titles and examples can differ.
                declared = VERSION.match(original[num - 1].strip()) if clean else None
                if declared:
                    version = declared[1].rstrip(".")
                    versions.add(version)
                    if policy.get("version") and policy["version"] != version:
                        add("version", "ERROR", num, [version, policy["version"]])
            if not path.lower().endswith(".md"):
                continue
            for raw in LINK.findall(line):
                if CHANNEL.fullmatch(raw):
                    downloads.add(raw)
                if re.match(r"^(?:[a-z][a-z0-9+.-]*:|/)", raw, re.I):
                    continue
                relative, _, fragment = raw.partition("#")
                target = unquote(relative.split("?")[0])
                target = posixpath.normpath(posixpath.join(posixpath.dirname(path), target)) if target else path
                if target not in paths and target not in dirs:
                    add("link", "ERROR" if entry else "WARNING", num, raw)
                elif fragment and target in docs and target.lower().endswith(".md"):
                    if target not in anchors:
                        anchors[target] = _anchors(docs[target])
                    if unquote(fragment) not in anchors[target]:
                        add("anchor", "WARNING", num, raw)
        if entry:
            facts[path] = (sorted(versions), sorted(downloads))
    if len(facts) > 1 and len({core.digest(item) for item in facts.values()}) > 1:
        path = sorted(facts)[0]
        add("bilingual", "WARNING", 1, facts)
    if policy.get("bilingual") and not (any("zh" in p.lower() for p in facts)
                                        and any("zh" not in p.lower() for p in facts)):
        path = "README.md"
        add("language-entry", "WARNING", 1, sorted(facts))
    return list(records.values())


def _index(policy, ids):
    if not isinstance(policy, dict) or set(policy) - {"projects", "exceptions"}:
        raise ValueError("invalid editorial policy")
    projects = policy.get("projects", {})
    if not isinstance(projects, dict) or set(projects) - {str(i) for i in ids}:
        raise ValueError("policy outside scope")
    for item in projects.values():
        if (not isinstance(item, dict) or set(item) - {"brands", "version", "bilingual"}
                or not isinstance(item.get("brands", []), list)
                or not all(isinstance(s, str) and 0 < len(s) <= 80 for s in item.get("brands", []))
                or not isinstance(item.get("version", ""), str)
                or type(item.get("bilingual", False)) is not bool):
            raise ValueError("invalid project")
    exceptions = set()
    for row in policy.get("exceptions", []):
        if (set(row) != {"id", "reason", "until"} or not core.HEX.fullmatch(row["id"])
                or not isinstance(row["reason"], str) or not row["reason"].strip()
                or row["id"] in exceptions):
            raise ValueError("invalid exception")
        if date.fromisoformat(row["until"]) >= core.now().date():
            exceptions.add(row["id"])
    return projects, exceptions


def review(snapshot, root, policy, previous=None):
    """A trusted previous report is a comparison aid, never permission to publish."""
    rows = snapshot["repositories"]
    projects, exceptions = _index(policy, {r["id"] for r in rows})
    old = {}
    if previous is not None:
        raw = previous.copy()
        stamp = raw.pop("digest")
        if (raw["schema"] != SCHEMA or raw["owner"] != snapshot["owner"]
                or raw["rules"] != RULES or stamp != core.digest(raw)):
            raise ValueError("invalid baseline")
        old = {r["id"]: r for r in raw["projects"]}
        for prior in old.values():
            if (not core.valid_id(prior["id"]) or type(prior["files"]) is not int
                    or type(prior["gaps"]) is not int or not isinstance(prior["findings"], list)):
                raise ValueError("invalid baseline row")
            for finding in prior["findings"]:
                if (set(finding) != {"id", "locator", "line", "rule", "severity", "new", "excepted"}
                        or not core.HEX.fullmatch(finding["id"]) or not core.HEX.fullmatch(finding["locator"])
                        or type(finding["line"]) is not int or finding["line"] < 1
                        or finding["severity"] not in {"INFO", "WARNING", "ERROR"}
                        or finding["rule"] not in {"sensitive", "local-path", "handoff", "style",
                                                   "duplicate", "version", "link", "brand", "anchor",
                                                   "bilingual", "language-entry"}):
                    raise ValueError("invalid baseline finding")
    results, blocked, pending = [], 0, 0
    total = snapshot["coverage"]["total"]
    uncovered = max(0, total - len(rows))
    root = Path(root).resolve(strict=True)
    for row in rows:
        rid, sha = row["id"], row["sha"]
        rules = projects.get(str(rid), {})
        prior = old.get(rid, {})
        known = {f["id"] for f in prior.get("findings", [])}
        result = dict(id=rid, sha=sha, policy=core.digest(rules), files=0, gaps=0, findings=[])
        path = root / row["name"]
        try:
            if not path.resolve().is_relative_to(root):
                raise ValueError
            if (sha and prior.get("sha") == sha and prior.get("policy") == result["policy"]
                    and prior.get("files") and not prior["gaps"]):
                result.update(files=prior["files"], reused=True)
                findings = [dict(f) for f in prior["findings"]]
            else:
                docs, names, gaps = _documents(path, sha)
                result.update(files=len(docs), gaps=gaps, reused=False)
                findings = inspect(rid, docs, names, rules)
        except (OSError, ValueError, subprocess.SubprocessError):
            result.update(gaps=1, reused=False)
            findings = []
        uncovered += int(bool(result["gaps"]) or not result["files"])
        for finding in findings:
            finding["new"] = finding["id"] not in known
            finding["excepted"] = finding["id"] in exceptions and finding["severity"] != "ERROR"
            if not finding["excepted"]:
                pending += 1
                blocked += int(finding["new"] and finding["severity"] == "ERROR")
        result["findings"] = findings
        results.append(result)
    status = "BLOCKED" if blocked else "PARTIAL" if uncovered or not snapshot["coverage"]["complete"] else "PASS"
    report = dict(schema=SCHEMA, rules=RULES, owner=snapshot["owner"], status=status,
                  observed_at=core.now().isoformat(), source=snapshot["digest"], projects=results,
                  coverage=dict(total=total, incomplete=uncovered, scope_complete=snapshot["coverage"]["complete"]),
                  new_errors=blocked, review=pending)
    return dict(report, digest=core.digest(report))
