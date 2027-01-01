"""Inspect immutable Git objects. Never checkout or execute a target's code."""
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import tempfile
import tomllib

from packaging.licenses import LICENSES, canonicalize_license_expression, InvalidLicenseExpression

NOTICE = re.compile(r"(?i)^(?:.*[-_.])?(?:licen[cs]es?|copying|copyright|notice|attribution|authors|third[-_ ]party(?:[-_ ]notices?)?|ofl|reuse)(?:[-_.].*)?$")
GNU = re.compile(r"(?i)\b(?:A?GPL|LGPL|GFDL)-\d\.\d(?![-\d])")
ASSET = {
    "font": "ttf otf woff woff2 ttc eot",
    "model": "onnx pt pth gguf safetensors tflite bin",
    "media": "png jpg jpeg gif webp wav mp3 mp4 svg ico webm ogg glb gltf",
    "data": "csv tsv sqlite db parquet jsonl geojson xlsx npy",
    "document": "pdf docx epub ipynb",
    "bundle": "zip exe msi dmg tgz wasm jar dll so 7z",
}
EXT = {ext: group for group, exts in ASSET.items() for ext in exts.split()}
SPDX = re.compile(r"SPDX-License-" r"Identifier:\s*([^\r\n]{1,200})")
META = {"package.json", "package-lock.json", "cargo.toml", "cargo.lock", "pyproject.toml",
        "uv.lock", "requirements.txt", "go.mod", "go.sum", "pnpm-lock.yaml", "yarn.lock",
        "composer.lock", "bun.lock", "packages.lock.json", "poetry.lock", "pom.xml"}


def check(expr):
    if not isinstance(expr, str) or not expr.strip():
        return "UNKNOWN"
    try:
        value = canonicalize_license_expression(expr)
    except InvalidLicenseExpression:
        return "INVALID"
    if GNU.search(value) or any(LICENSES.get(t.lower(), {}).get("deprecated")
                                for t in re.findall(r"[\w.-]+", value)):
        return "AMBIGUOUS"
    if "LicenseRef-" in value:
        return "CUSTOM"
    return value


def expression(match, *, markdown=False):
    """A generated comment can end at an escaped newline inside a source literal."""
    raw = match.group(1).split("*/")[0].split("-->")[0].strip()
    # A quoted header in a Markdown table ends before the next column.
    # Do not truncate bare markers or reinterpret strings in source code.
    if markdown and match.start() and match.string[match.start() - 1] == "`":
        value, delimiter, _ = raw.partition("`")
        if delimiter:
            return value.strip()
    if r"\n" in raw:
        text = match.string
        left = text[text.rfind("\n", 0, match.start()) + 1:match.start()]
        if re.search(r"""["'`](?://|#)\s*$|['"]@echo off\\nrem\s*$""", left):
            return raw.split(r"\n", 1)[0].strip()
    return raw


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], timeout=180)


def blobs(root, files):
    with tempfile.TemporaryFile() as ids:
        for _, sha in files:
            ids.write(sha.encode() + b"\n")
        ids.seek(0)
        with subprocess.Popen(["git", "-C", str(root), "cat-file", "--batch"],
                              stdin=ids, stdout=subprocess.PIPE) as proc:
            for path, sha in files:
                oid, kind, length = proc.stdout.readline().split()
                if oid.decode() != sha or kind != b"blob":
                    raise ValueError("object mismatch")
                data = proc.stdout.read(int(length))
                if proc.stdout.read(1) != b"\n":
                    raise ValueError("short read")
                yield path, data
            if proc.wait():
                raise ValueError("incomplete object scan")


def manifest(path, name, text, out):
    def dep(package, version, license_id, usage):
        out["dependencies"].append([path, package, version, license_id, usage])
    try:
        if name.endswith(".json"):
            data = json.loads(text)
            if name == "package.json":
                out["manifests"][path] = data.get("license")
                for group in ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies"):
                    for pkg, spec in data.get(group, {}).items():
                        out["declared"].append([path, pkg, spec, group])
            elif name == "package-lock.json":
                if "packages" not in data:
                    out["limitations"].append(path)
                for key, package in data.get("packages", {}).items():
                    if not key:
                        out["manifests"][path] = package.get("license")
                    elif not package.get("link"):
                        dep(package.get("name", key.split("node_modules/")[-1]), package.get("version"),
                            package.get("license"), "dev" if package.get("dev") else "runtime-or-optional")
            else:
                out["limitations"].append(path)
        elif name in {"cargo.toml", "pyproject.toml", "cargo.lock", "uv.lock", "poetry.lock"}:
            data = tomllib.loads(text)
            if name.endswith(".lock"):
                for item in data.get("package", []):
                    if item.get("source"):
                        dep(item["name"], item.get("version"), item.get("license"), "locked")
            else:
                pkg = data.get("package", data.get("project", data.get("workspace", {}).get("package", {})))
                if pkg:
                    out["manifests"][path] = pkg.get("license", pkg.get("license-file"))
                for group in ("dependencies", "dev-dependencies", "build-dependencies"):
                    for key, spec in data.get(group, {}).items():
                        out["declared"].append([path, key, spec, group])
                for spec in pkg.get("dependencies", []):
                    out["declared"].append([path, spec, None, "python"])
        else:
            out["limitations"].append(path)
    except (ValueError, KeyError, AttributeError, TypeError):
        out["limitations"].append(path)


def verify_scope(text, objects):
    """A path may keep its name after the reviewed content has changed."""
    try:
        notice = json.loads(text)
        if not isinstance(notice, dict):
            return ["INVALID_MANIFEST"]
        if "files" not in notice and "spdxExpression" not in notice:
            return []  # Directory rules are monitored by the manifest fingerprint.
        rows = notice["files"]
        if (not isinstance(rows, list) or not rows or check(notice["spdxExpression"])
                in {"INVALID", "AMBIGUOUS", "CUSTOM", "UNKNOWN"}):
            return ["INVALID_MANIFEST"]
        expected = {item["path"]: item["blob"] for item in rows}
        if (len(expected) != len(rows) or any(
                not isinstance(path, str) or not re.fullmatch("[a-f0-9]{40}", oid)
                for path, oid in expected.items())):
            return ["INVALID_MANIFEST"]
        return sorted(path for path, oid in expected.items() if objects.get(path) != oid)
    except (KeyError, TypeError, ValueError):
        return ["INVALID_MANIFEST"]


def scan(root, sha):
    if not re.fullmatch("[a-f0-9]{40}", sha):
        raise ValueError("full SHA required")
    out = dict(head=sha, notices={}, assets={}, spdx={}, manifests={}, readme={}, locks={},
               dependencies=[], declared=[], limitations=[], provenance={}, submodules={}, files=0)
    files = []
    objects = {}
    for row in git(root, "ls-tree", "-rlz", sha).split(b"\0"):
        if not row:
            continue
        meta, raw = row.split(b"\t", 1)
        mode, kind, oid, size = meta.decode().split()
        path = raw.decode("utf-8", "replace")
        p = PurePosixPath(path)
        name = p.name.lower()
        out["files"] += 1
        if kind == "commit":
            out["submodules"][path] = oid
            continue
        if mode in {"100644", "100755"}:
            objects[path] = oid
        if path == "licensing.json":
            out["scopeErrors"] = ["UNREADABLE"]
        # The generated registry describes grants and otherwise hashes itself.
        if path != "policy/license-inventory.json" and (
                NOTICE.match(name) or name == "licensing.json"
                or "licenses" in (part.lower() for part in p.parts)):
            out["notices"][path] = oid
        if name in META or name.endswith((".csproj", ".fsproj", ".gradle", ".gemspec")):
            out["locks"][path] = oid
        ext = p.suffix.lower()[1:]
        category = EXT.get(ext)
        if re.search(r"(?i)(^|/)(vendor(ed)?|third[-_]?party|external|node_modules)/", path):
            out["assets"].setdefault("vendor", []).append(path)
        if category or (ext == "json" and re.search("(?i)data|catalog|corpus|fixture|source|record", path)):
            out["assets"].setdefault(category or "data", []).append(path)
        if mode == "120000" or int(size) > 4_000_000:
            out["limitations"].append(path)
        elif not category or ext in {"svg", "csv", "tsv", "jsonl"}:
            files.append((path, oid))
    for path, data in blobs(root, files):
        if b"\0" in data[:2048] or data.startswith(b"version https://git-lfs.github.com/spec/"):
            out["limitations"].append(path)
            continue
        name = PurePosixPath(path).name.lower()
        text = data.decode("utf-8-sig", "replace")
        if path == "licensing.json":
            out["scopeErrors"] = verify_scope(text, objects)
        if path in out["locks"]:
            manifest(path, name, text, out)
        if name.startswith("readme"):
            out["readme"][path] = sorted(set(re.findall(
                r"(?i)\b(?:MIT|(?:A?GPL|LGPL|MPL|Apache)[- v.]*\d(?:\.\d)?(?:-only|-or-later)?|CC-BY[-\w.]+)\b", text)))
        if "SPDX-License-" + "Identifier:" in text and not path.endswith((".json", ".jsonl")):
            found = [expression(m, markdown=name.endswith((".md", ".markdown"))) for m in SPDX.finditer(text)]
            if found:
                out["spdx"][path] = sorted(set(found))
        if re.search(r"(?i)copyright\s+(?:\(c\)|\d)|©|generated (?:by|with)|AI[- ](?:assisted|generated)|改编自|翻译自|转载自", text):
            out["provenance"][path] = sorted(set(re.findall(
                r"(?i)copyright\s+(?:\(c\)|\d)|©|generated (?:by|with)|AI[- ](?:assisted|generated)|改编自|翻译自|转载自", text)))
    return out


def history(root, sha):
    counts = {}
    for line in git(root, "log", "--format=%H%x09%an", sha).decode(errors="replace").splitlines():
        commit, author = line.split("\t", 1)
        row = counts.setdefault(author, dict(latest=commit, count=0))
        row.update(first=commit, count=row["count"] + 1)
    changes = git(root, "log", "--format=%H", sha, "--", "LICENSE*", "COPYING*", "NOTICE*")
    return dict(authors=counts, licenseCommits=changes.decode().split(),
                shallow=git(root, "rev-parse", "--is-shallow-repository").strip() == b"true")
