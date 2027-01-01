# SPDX-License-Identifier: AGPL-3.0-only
"""Offline review of the exact Git objects in a verified public PFGAV snapshot."""

from datetime import date
from collections import Counter
import os
from pathlib import Path
import posixpath
import re
import subprocess
from urllib.parse import unquote

from . import core

SCHEMA = "pfgav-editorial/1"
RULES = "editorial-3"
LIMIT = 8 * 1024**2
PROSE = re.compile(r"\.(?:md|mdx|rst|txt|html?)$", re.I)
SOURCE = re.compile(r"\.(?:[cm]?[jt]sx?|css|vue|svelte|json|[ym]ml|toml|py|rs|go|ps1|sh|cs|po)$", re.I)
PROTECTED = re.compile(r"(^|/)(vendor|third[-_]party|node_modules|generated|fixtures?|snapshots?|"
                       r"datasets?|evidence|dist|build|_posts|quotes)(/|$)", re.I)
MARK = re.compile(r"^(?:`{3,}|~{3,})")
LINK = re.compile(r"!?\[[^]\n]{0,512}\]\(([^()\s]+)\)")
VERSION = re.compile(r"^(?:current (?:release|version)|当前(?:发行)?版本)\s*[:：]\s*`?v?([0-9][\w.+-]*)", re.I)
SENSITIVE = re.compile(r"(?:\bgh[pousr]_[A-Za-z0-9]{36}\b|\bgithub_pat_[\w]{50,255}\b|"
                       r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----\s+[a-zA-Z0-9+/]{32})")
LOCAL = re.compile(r"(?<![\w.])(?:[A-Za-z]:[/\\]+(?i:users|github|workspace)[/\\]+|/(?:home|Users)/)[^/\s\\]+[/\\]")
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


class Documents(dict):
    """One decoded value per blob, with a separate entry for each file path."""

    def __init__(self):
        super().__init__()
        self.stats = Counter()
        self.missing = []
        self.blobs = {}


def _decode(path, data):
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16"), "utf16"
    if b"\0" in data:
        raise ValueError("binary")
    try:
        return data.decode("utf-8-sig"), "utf8"
    except UnicodeDecodeError:
        # Only tolerate legacy encodings in plain-text notices. Never guess code.
        if path.lower().endswith(".txt") and re.search(r"license|notice", path, re.I):
            return data.decode("cp1252"), "cp1252-candidate"
        raise


def _pinned(repo, modules, gitlinks):
    """Use explicit sibling clones only. Never interpret .gitmodules URLs."""
    for path, spec in modules.items():
        if (not isinstance(spec, dict) or set(spec) != {"name", "sha"}
                or not core.NAME.fullmatch(spec["name"]) or spec["name"] in {".", ".."}
                or path not in gitlinks or gitlinks[path] != spec["sha"]):
            raise ValueError("unbound module")
        clone = repo.parent / spec["name"]
        if clone.is_symlink() or not clone.resolve().is_relative_to(repo.parent.resolve()):
            raise ValueError("invalid module root")
        yield path, clone, spec["sha"]


def _documents(repo, sha, modules=None):
    if not core.SHA.fullmatch(sha or "") or not ((repo / ".git").exists() or
                                                (repo / "objects").is_dir() and (repo / "HEAD").is_file()):
        raise ValueError("snapshot object unavailable")
    tree = _git(repo, ["ls-tree", "-r", "-z", "-l", sha])
    paths, selected, docs = set(), {}, Documents()
    groups, batch_bytes, total_bytes, count = [[]], 0, 0, 0
    links = {}
    gitlinks = {}

    def gap(path, reason):
        docs.missing.append((path, reason))

    for raw in tree.split(b"\0"):
        if not raw:
            continue
        info, name = raw.split(b"\t", 1)
        mode, kind, oid, size = info.split()
        path = name.decode("utf-8")
        paths.add(path)
        if mode == b"160000" and kind == b"commit":
            gitlinks[path] = oid.decode()
        if not (PROSE.search(path) or SOURCE.search(path)):
            continue
        if kind != b"blob":
            gap(path, "not-blob")
            continue
        size = int(size)
        if size > LIMIT or (mode == b"120000" and size > 4096):
            gap(path, "size")
            continue
        if count >= 20_000 or total_bytes + size > 128 * 1024**2:
            gap(path, "budget")
            continue
        count += 1
        total_bytes += size
        if oid not in selected:
            if batch_bytes + size > 16 * 1024**2 or len(groups[-1]) >= 1000:
                groups.append([])
                batch_bytes = 0
            groups[-1].append(oid)
            batch_bytes += size
            selected[oid] = []
        selected[oid].append((path, mode))
    for group in groups:
        if not group:
            continue
        raw = _git(repo, ["cat-file", "--batch"], b"".join(oid + b"\n" for oid in group))
        i = 0
        for expected in group:
            end = raw.index(b"\n", i)
            header = raw[i:end].split()
            if header == [expected, b"missing"]:
                for path, _ in selected[expected]:
                    gap(path, "missing-blob")
                i = end + 1
                continue
            oid, kind, size = header
            if oid != expected or kind != b"blob" or int(size) > LIMIT:
                raise ValueError("object mismatch")
            content = raw[end + 1:end + 1 + int(size)]
            i = end + 2 + int(size)
            if len(content) != int(size) or raw[i-1:i] != b"\n":
                raise ValueError("short object")
            cache = {}
            for path, mode in selected[expected]:
                if mode == b"120000":
                    # Resolve against Git names only. Never open a filesystem link.
                    try:
                        target = content.decode("utf8")
                    except UnicodeDecodeError:
                        gap(path, "link-encoding")
                        continue
                    links[path] = posixpath.normpath(posixpath.join(posixpath.dirname(path), target))
                    continue
                legacy = bool(re.search(r"(license|notice).*\.txt$", path, re.I))
                try:
                    if legacy not in cache:
                        cache[legacy] = _decode(path, content)
                    docs[path], encoding = cache[legacy]
                except UnicodeDecodeError:
                    gap(path, "encoding")
                    continue
                except ValueError:
                    gap(path, "binary")
                    continue
                docs.blobs[path] = oid.decode()
                docs.stats[encoding] += 1
                if int(size) > 2_000_000:
                    docs.stats["large"] += 1
                if re.search(r"(?i)@generated|generated by|do not edit|自动生成", docs[path][:1024]):
                    docs.stats["generated"] += 1
    direct = set(docs)
    # Read only direct blob targets referenced by selected symlinks.
    for prefix, clone, pin in _pinned(repo, modules or {}, gitlinks):
        if not (clone / ".git").exists() or _git(clone, ["cat-file", "-t", pin]).strip() != b"commit":
            raise ValueError("missing module commit")
        docs.stats["pinned-modules"] += 1
        for target in sorted(set(links.values())):
            if not target.startswith(prefix + "/") or target in direct:
                continue
            rel = target[len(prefix) + 1:]
            spec = pin + ":" + rel
            info = _git(clone, ["ls-tree", "-z", pin, "--", ":(literal)" + rel])
            if not info or not info.startswith((b"100644 blob ", b"100755 blob ")):
                continue
            size = int(_git(clone, ["cat-file", "-s", spec]))
            if size > LIMIT or total_bytes + size > 128 * 1024**2 or count >= 20_000:
                continue
            total_bytes += size
            count += 1
            try:
                docs[target], encoding = _decode(rel, _git(clone, ["cat-file", "blob", spec]))
            except ValueError:
                continue
            docs.blobs[target] = info.split(b"\t", 1)[0].split()[2].decode()
            docs.stats[encoding] += 1
            direct.add(target)
            paths.add(target)
    for path, target in links.items():
        seen = {path}
        while target in links and target not in seen and len(seen) <= 32:
            seen.add(target)
            target = links[target]
        if target in direct and target not in links:
            docs.stats["linked-to-reviewed-file"] += 1
        else:
            gap(path, "link-target")
    docs.stats["unique-blobs"] = len(selected)
    docs.stats["batches"] = sum(bool(group) for group in groups)
    return docs, paths, len(docs.missing)


def _lines(text, *, keep_code=False):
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
            yield number, line if keep_code else re.sub(r"`[^`\n]*`", "", line)


def _anchors(text):
    anchors, counts = set(), {}
    for _, line in _lines(text, keep_code=True):
        if re.match(r"^#{1,6} ", line):
            title = re.sub(r"\[([^]]+)\]\([^)]+\)", r"\1", line.lstrip("# ").strip())
            title = re.sub(r"<[^>]+>|\s+#+$", "", title)
            slug = re.sub(r"[^\w -]", "", title.lower()).replace(" ", "-")
            suffix = counts.get(slug, 0)
            candidate = slug if not suffix else f"{slug}-{suffix}"
            while candidate in anchors:
                suffix += 1
                candidate = f"{slug}-{suffix}"
            counts[slug] = suffix + 1
            anchors.add(candidate)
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
        prior = prior_raw = ""
        original = text.splitlines()
        for num, line in _lines(text):
            clean = line.strip()
            if HANDOFF.search(line):
                add("handoff", "WARNING", num, clean)
            if STYLE.search(line):
                add("style", "INFO", num, clean)
            if clean and len(clean) >= 40 and clean == prior and original[num - 1].strip() == prior_raw:
                add("duplicate", "WARNING", num, clean)
            if clean:
                prior, prior_raw = clean, original[num - 1].strip()
            if entry:
                for brand in policy.get("brands", []):
                    for hit in re.finditer(r"(?<!\w)" + re.escape(brand) + r"(?!\w)",
                                           re.sub(r"\]\([^)]+\)", "]", line), re.I):
                        if hit.group() != brand and not (hit.start() and hit.string[hit.start() - 1] == "/"):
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
            # A navigation stub links to the actual language editions.
            destinations = LINK.findall(text)
            stub = (destinations and all(ENTRY.fullmatch(d) and d in docs and d != path
                                         for d in destinations)
                    and all(not LINK.sub("", line).strip(" ·|") or line.startswith("# ")
                            for line in text.splitlines()))
            if not stub:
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


def review(snapshot, root, policy, previous=None, *, evidence=None, reviews=None):
    """A trusted previous report is a comparison aid, never permission to publish."""
    from . import editorial_queue
    rows = snapshot["repositories"]
    plans, receipts, shards = editorial_queue.load({} if reviews is None else reviews, {r["id"] for r in rows})
    reading = []
    projects, exceptions = _index(policy, {r["id"] for r in rows})
    evidence = {} if evidence is None else evidence
    if not isinstance(evidence, dict) or set(evidence) - {str(r["id"]) for r in rows}:
        raise ValueError("evidence outside inventory")
    old = {}
    if previous is not None:
        raw = previous.copy()
        stamp = raw.pop("digest")
        if (raw["schema"] != SCHEMA or raw["owner"] != snapshot["owner"]
                or raw["rules"] not in {"editorial-1", "editorial-2", RULES} or stamp != core.digest(raw)):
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
        plan = plans.get(str(rid), {})
        path = root / row["name"]
        try:
            if not path.resolve().is_relative_to(root):
                raise ValueError
            if (reviews is None and not prior.get("modules") and sha and previous and previous["rules"] == RULES and prior.get("sha") == sha and prior.get("policy") == result["policy"]
                    and prior.get("files") and not prior["gaps"]):
                allowed = {"utf16", "utf8", "cp1252-candidate", "large", "generated",
                           "linked-to-reviewed-file", "unique-blobs", "batches"}
                reads = prior.get("reads", {})
                if not isinstance(reads, dict) or set(reads) - allowed or any(
                        type(v) is not int or v < 0 for v in reads.values()):
                    raise ValueError("invalid read counts")
                result.update(files=prior["files"], reused=True, reads=reads, unread=[])
                findings = [dict(f) for f in prior["findings"]]
            else:
                modules = plan.get("modules", {})
                if modules:
                    result["modules"] = core.digest(modules)
                    docs, names, gaps = _documents(path, sha, modules)
                else:
                    docs, names, gaps = _documents(path, sha)
                if reviews is not None:
                    result["reading"] = list(editorial_queue.items(row, docs, plan, receipts, shards))
                    reading.extend(result["reading"])
                result.update(files=len(docs), gaps=gaps, reused=False)
                result["reads"] = dict(getattr(docs, "stats", {}))
                result["unread"] = [dict(locator=core.digest([rid, path]), reason=why)
                                    for path, why in getattr(docs, "missing", [])]
                findings = inspect(rid, docs, names, rules)
        except (OSError, ValueError, subprocess.SubprocessError):
            result.update(gaps=1, reused=False, unread=[dict(reason="snapshot-unavailable")])
            findings = []
        uncovered += int(bool(result["gaps"]) or not result["files"])
        for finding in findings:
            finding["new"] = finding["id"] not in known
            finding["excepted"] = finding["id"] in exceptions and finding["severity"] != "ERROR"
            if not finding["excepted"]:
                pending += 1
                blocked += int(finding["new"] and finding["severity"] == "ERROR")
        result["findings"] = findings
        result["prior_unmatched"] = sorted(known - {f["id"] for f in findings})
        result["prior_errors_unmatched"] = [
            f["id"] for f in prior.get("findings", [])
            if f["severity"] == "ERROR" and f["id"] in result["prior_unmatched"]
        ]
        result["history"] = {"coverage": "NOT_REQUESTED"}
        if str(rid) in evidence:
            from .editorial_history import examine
            if not path.resolve().is_relative_to(root):
                raise ValueError("invalid clone")
            detail = examine(path, sha, evidence[str(rid)], _git)
            result["history"] = detail
            if (detail["coverage"] != "COMPLETE_FOR_HEAD" and result["files"]
                    and not result["gaps"]):
                uncovered += 1
            previous_errors = {f["locator"] for f in prior.get("history", {}).get("queue", [])
                               if f.get("severity") == "ERROR"}
            for check in detail["queue"]:
                check["new"] = check["locator"] not in previous_errors if check["severity"] == "ERROR" else None
            blocked += sum(f["new"] is True for f in detail["queue"])
            pending += len(detail["queue"])
        results.append(result)
    history_errors = any(r["history"].get("errors") for r in results)
    status = "BLOCKED" if blocked or history_errors else "PARTIAL" if uncovered or not snapshot["coverage"]["complete"] else "PASS"
    report = dict(schema=SCHEMA, rules=RULES, owner=snapshot["owner"], status=status,
                  observed_at=core.now().isoformat(), source=snapshot["digest"], projects=results,
                  coverage=dict(total=total, incomplete=uncovered, scope_complete=snapshot["coverage"]["complete"]),
                  new_errors=blocked, review=pending,
                  open_errors=sum(f["severity"] == "ERROR" for r in results for f in r["findings"])
                  + sum(r["history"].get("errors", 0) for r in results))
    if reviews is not None:
        report["reading"] = editorial_queue.coverage(reading, receipts)
    return dict(report, digest=core.digest(report))
