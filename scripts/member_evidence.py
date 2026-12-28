"""Bounded read-only distribution observations. File coverage never promotes a BOM."""
from email.parser import BytesParser
import hashlib
import io
import json
from pathlib import Path
import stat
import tarfile
import unicodedata
import zipfile

ZIP = (".zip", ".jar", ".whl", ".xpi", ".apk", ".docx")
TAR = (".tgz", ".tar", ".tar.gz", ".tar.bz2", ".crate")
MAX = 1024**3
NESTED = 32 * 1024**2


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def inspect(path, name, expected, *, strict=True):
    if sha(path) != expected:
        raise ValueError("wrong subject")
    files, components, warnings, notices = [], [], [], []
    budget = MAX
    count = 0

    def issue(code, location):
        if strict:
            raise ValueError(code)
        warnings.append(dict(reason=code, path=location))

    def archive(source, filename, prefix, depth):
        names = set()

        def check(key, length):
            nonlocal budget, count
            key = key.removeprefix("./")
            count += 1
            budget -= length
            if count > 50000 or length < 0 or budget < 0:
                raise ValueError("budget")
            if (not key or "\\" in key or ":" in key or any(ord(c) < 32 for c in key)
                    or any(p in ("", ".", "..") or p.endswith((" ", ".")) for p in key.split("/"))):
                raise ValueError("unsafe path")
            folded = unicodedata.normalize("NFC", key).casefold()
            if folded in names:
                issue("duplicate or case collision", prefix + [key])
            names.add(folded)
            return key

        def member(reader, key, size):
            loc = prefix + [key]
            low = key.lower()
            nested = low.endswith(ZIP + TAR)
            metadata = low.endswith((".dist-info/metadata", "/pkg-info")) or low.split("/")[-1] == "package.json"
            capture = (nested and size <= NESTED and depth < 2) or (metadata and size <= 1048576)
            buf, h, total = io.BytesIO(), hashlib.sha256(), 0
            while block := reader.read(1024**2):
                total += len(block)
                if total > size:
                    raise ValueError("oversized member")
                h.update(block)
                if capture:
                    buf.write(block)
            if total != size:
                raise ValueError("truncated member")
            row = dict(path=loc, sha256=h.hexdigest(), size=size)
            files.append(row)
            if low.split("/")[-1].startswith(("license", "notice", "copying", "third_party", "third-party")):
                notices.append(row)
            if nested:
                if not capture:
                    issue("nested budget", loc)
                else:
                    buf.seek(0)
                    archive(buf, low, loc, depth + 1)
            if metadata and capture:
                try:
                    if low.endswith("package.json"):
                        dep = json.loads(buf.getvalue())
                        if not isinstance(dep, dict):
                            raise ValueError()
                        pkg, version, license_id = dep.get("name"), dep.get("version"), dep.get("license")
                        ecosystem = "npm"
                    else:
                        dep = BytesParser().parsebytes(buf.getvalue(), headersonly=True)
                        pkg, version = dep.get("Name"), dep.get("Version")
                        license_id, ecosystem = dep.get("License-Expression"), "pypi"
                    if all(isinstance(v, str) and 0 < len(v) <= 256 for v in (pkg, version)):
                        components.append(dict(name=pkg, version=version, ecosystem=ecosystem,
                                               declaration=license_id if isinstance(license_id, str)
                                               and len(license_id) <= 128 else None, evidence=row))
                except (ValueError, RecursionError, UnicodeError):
                    issue("unreadable metadata", loc)

        if filename.lower().endswith(ZIP):
            with zipfile.ZipFile(source) as z:
                for item in z.infolist():
                    if (item.orig_filename != item.filename or stat.S_ISLNK(item.external_attr >> 16)
                            or item.flag_bits & 1 or (item.is_dir() and item.file_size)):
                        raise ValueError("unsupported zip entry")
                    key = check(item.filename.removesuffix("/"), item.file_size)
                    if not item.is_dir():
                        with z.open(item) as stream:
                            member(stream, key, item.file_size)
        elif filename.lower().endswith(TAR):
            with tarfile.open(fileobj=source, mode="r|*") as tar:
                for item in tar:
                    if item.isdir() and item.name == ".":
                        continue
                    key = check(item.name, item.size)
                    if not item.isdir():
                        if not item.isfile() or item.issparse():
                            raise ValueError("link or special member")
                        with tar.extractfile(item) as stream:
                            member(stream, key, item.size)
        else:
            issue("unsupported container", prefix)

    with path.open("rb") as source:
        magic = source.read(8)
        source.seek(0)
        if name.lower().endswith(ZIP + TAR):
            archive(source, name, [], 0)
            kind = "zip" if name.lower().endswith(ZIP) else "tar"
            if not files:
                issue("empty", [])
        else:
            kind = next((fmt for sig, fmt in [(b"MZ", "MZ"), (b"\x7fELF", "ELF"), (b"\0asm", "WASM"),
                         (bytes.fromhex("d0cf11e0a1b11ae1"), "CFB"), (b"7z\xbc\xaf\x27\x1c", "7z")]
                         if magic.startswith(sig)), "other")
            issue("no member parser", [])
    if sha(path) != expected:
        raise ValueError("changed subject")
    return dict(schema=1, subject=expected, container=kind, files=files, expanded=MAX-budget,
                manifest="VERIFIED" if not warnings else "UNKNOWN", warnings=warnings,
                notices=notices, componentEvidence=components, componentCoverage="UNKNOWN")
