"""Verify archive digest and identify notice candidates without extracting or executing files."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import tempfile
from urllib.parse import quote
import zipfile


def inspect(path, expected):
    with path.open("rb") as f:
        actual = "sha256:" + hashlib.file_digest(f, "sha256").hexdigest()
    if expected != actual:
        raise ValueError("missing or mismatched digest")
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            names = [i.filename for i in z.infolist() if not i.is_dir() and i.file_size]
    else:
        with tarfile.open(path, "r:*") as tar:
            names = [m.name for m in tar if m.isfile() and m.size]
    return dict(digest=actual, members=len(names),
                licenses=sum(bool(re.search("(?i)licen[cs]e|copying", n)) for n in names),
                notices=sum(bool(re.search("(?i)notice|copyright|third.party|credits|attribution", n)) for n in names),
                revisionFiles=sum(bool(re.search("(?i)(version|build-manifest|revision)\\.json$", n)) for n in names))


def probe(name, release, limit):
    if not re.fullmatch(r"[\w.-]+", name) or name in {".", ".."} or release["draft"]:
        raise ValueError("not a public release")
    result = {}
    with tempfile.TemporaryDirectory() as tmp:
        for asset, size, sha in release["assets"]:
            if not asset.lower().endswith((".zip", ".tar.gz", ".tgz", ".xpi", ".apk", ".nupkg")):
                result[asset] = "FORMAT_REVIEW"
                continue
            if size > limit:
                result[asset] = "SIZE_REVIEW"
                continue
            url = ("https://github.com/styayur/" + name + "/releases/download/"
                   + quote(release["tag"], safe="") + "/" + quote(asset, safe=""))
            path = Path(tmp) / "archive"
            try:
                subprocess.run(["curl", "--proto", "=https", "--proto-redir", "=https", "-fsL",
                                "--max-time", "60", "--max-filesize", str(limit), "-o", str(path), url],
                               check=True, timeout=65)
                result[asset] = inspect(path, sha)
            except (OSError, subprocess.SubprocessError, tarfile.TarError, zipfile.BadZipFile, ValueError):
                result[asset] = "UNVERIFIED"
    return result


if __name__ == "__main__":
    inventory = json.loads(Path("policy/license-inventory.json").read_text(encoding="utf8"))
    row, = [item for item in inventory["repositories"] if item["name"] == sys.argv[1]]
    print(json.dumps(probe(row["name"], row["latestObserved"], int(sys.argv[2])), indent=2))
