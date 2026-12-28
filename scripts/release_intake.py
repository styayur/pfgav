"""Anonymous incremental intake. Never install, extract or execute publisher content."""
from datetime import datetime, timezone
from hashlib import file_digest
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from urllib.parse import quote

from trust import decide, fingerprint

LIMIT = 512 * 1024**2


def fetch(url, path, size):
    env = {k: os.environ[k] for k in ("PATH", "SYSTEMROOT") if k in os.environ}
    subprocess.run(["curl", "-q", "--proto", "=https", "--proto-redir", "=https", "-fsSL",
                    "--max-time", "90", "--retry", "1", "--max-filesize", str(size),
                    "-o", str(path), url], check=True, timeout=190, env=env, stderr=subprocess.DEVNULL)


def intake(name, rid, releases, tags, changes, download=fetch):
    requested = set(changes["added"] + changes["changed"])
    entries = [(r, a) for r in releases for a in r["assets"] if "a" + str(a["id"]) in requested]
    if len(entries) > 50 or sum(a["size"] for _, a in entries) > LIMIT:
        raise ValueError("download budget exceeded")
    results = {}
    for release, asset in entries:
        tag, filename, size = release["tag_name"], asset["name"], asset["size"]
        if (not re.fullmatch(r"[a-zA-Z0-9_.-]+", name) or name in {".", ".."}
                or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9.+_-]*", tag)
                or not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.+-]*", filename)
                or not 0 < size <= LIMIT):
            raise ValueError("unsupported asset")
        url = f"https://github.com/styayur/{name}/releases/download/{tag}/" + quote(filename)
        if url != asset["browser_download_url"]:
            raise ValueError("unexpected public URL")
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "subject"
            download(url, path, size)
            with path.open("rb") as stream:
                actual = file_digest(stream, "sha256").hexdigest()
            if path.stat().st_size != size or "sha256:" + actual != asset["digest"]:
                raise ValueError("unexpected downloaded bytes")
        now = datetime.now(timezone.utc)
        key = "a" + str(asset["id"])
        subject = dict(version=1, id=f"artifact:{rid}:{asset['id']}", repository=rid,
                       release=release["id"], name=filename, tag=tag, size=size,
                       commit=tags[tag], sha256=actual, publisher="UNVERIFIED",
                       hold=key in changes["changed"])
        from datetime import timedelta
        fact = dict(subject=fingerprint(subject), rule="download", source=url, verifier="intake.1",
                    result="VERIFIED", collected=now.isoformat(), expires=(now + timedelta(days=30)).isoformat())
        # Apply the stricter obligations until release applicability is reviewed.
        decision = decide(subject, [fact], now, active=True, new_release=True)
        results[key] = dict(binding=subject, evidence=fact, decision=decision)
    return results
