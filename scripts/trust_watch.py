"""Compare all public release identities against an independently frozen inventory."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess
import sys
import time

from release_intake import intake
from trust import fingerprint, VERSION

ROOT = Path(__file__).resolve().parents[1]


def pages(path):
    for attempt in range(4):
        try:
            result = subprocess.run(["gh", "api", "--paginate", "--slurp", path + "?per_page=100"],
                                    capture_output=True, timeout=90)
            if result.returncode == 0:
                chunks = json.loads(result.stdout)
                if not chunks or any(not isinstance(c, list) for c in chunks):
                    raise ValueError("invalid pages")
                if any(len(c) != 100 for c in chunks[:-1]):
                    raise ValueError("partial page")
                return [v for part in chunks for v in part]
            if b"HTTP 403" in result.stderr and b"rate limit" not in result.stderr.lower():
                raise PermissionError("read access unavailable")
        except subprocess.TimeoutExpired:
            pass
        if attempt < 3:
            time.sleep(2 ** attempt)
    raise RuntimeError("API unavailable")


def snapshot(releases, tags):
    receipts = {}
    seen = set()
    for r in releases:
        if r["draft"]:
            continue
        tag = r["tag_name"]
        commit = tags.get(tag)
        if not commit or not re.fullmatch("[a-f0-9]{40}", commit):
            raise ValueError("missing tag")
        key = "r" + str(int(r["id"]))
        if key in receipts or tag in seen:
            raise ValueError("duplicate release")
        seen.add(tag)
        receipts[key] = fingerprint([tag, commit, r["published_at"], r["prerelease"]])
        for a in r["assets"]:
            aid = "a" + str(int(a["id"]))
            if aid in receipts:
                raise ValueError("duplicate asset")
            if not re.fullmatch("sha256:[a-f0-9]{64}", a.get("digest") or ""):
                raise ValueError("missing digest")
            receipts[aid] = fingerprint([key, tag, commit, a["name"], a["size"],
                                         a["updated_at"], a["browser_download_url"], a["digest"]])
    return receipts


def delta(old, current):
    return dict(added=sorted(current.keys() - old.keys()), removed=sorted(old.keys() - current.keys()),
                changed=sorted(k for k in old.keys() & current.keys() if old[k] != current[k]))


# Skimmer-Scraper v0.21.1. Only this reviewed release set may use two batches.
# The fingerprint binds the publication record and each asset through snapshot().
REVIEWED_INTAKE = {
    1450106896: ("Skimmer-Scraper", 503465994, 324560549, "a969610783",
                 "dfc5de0c2541ab45645315b03ffc64d82c48ee968202fd74354e4747e7f279e2"),
}


def reviewed_intake(name, rid, releases, tags, changes):
    spec = REVIEWED_INTAKE.get(rid)
    if spec is None:
        return intake(name, rid, releases, tags, changes)

    repository, release_id, publisher, separate, pin = spec
    selected = [r for r in releases if r["id"] == release_id]
    if name != repository or len(selected) != 1:
        raise ValueError("reviewed release missing")
    release = selected[0]
    identities = snapshot(selected, tags)
    if (separate not in identities or fingerprint(identities) != pin
            or release["author"]["id"] != publisher
            or any(a["uploader"]["id"] != publisher for a in release["assets"])):
        raise ValueError("reviewed release identity changed")
    if not identities.keys() & set(changes["added"]):
        return intake(name, rid, releases, tags, changes)
    if not identities.keys() <= set(changes["added"]):
        raise ValueError("incomplete reviewed release")

    # Each call keeps the original limits, anonymous downloads and decisions.
    # A later addition cannot share either batch or inherit its allowance.
    assets = {k for k in identities if k.startswith("a")}
    remaining = dict(changes, added=sorted(set(changes["added"]) - identities.keys()))
    results = intake(name, rid, releases, tags, remaining)
    for batch in ({separate}, assets - {separate}):
        part = intake(name, rid, selected, tags, dict(added=sorted(batch), changed=[], removed=[]))
        if part.keys() != batch or part.keys() & results.keys():
            raise ValueError("incomplete or overlapping release intake")
        results.update(part)
    return results


def collect(name, rid, old, fetch=pages):
    # Public metadata only. Never write remote names, URLs, errors, or source content to the export.
    root = "repos/styayur/" + name
    meta = json.loads(subprocess.check_output(["gh", "api", root], stderr=subprocess.DEVNULL, timeout=30))
    if meta["id"] != rid or meta["visibility"] != "public" or meta["full_name"] != "styayur/" + name:
        raise PermissionError("scope")
    releases = [r for r in fetch(root + "/releases") if not r["draft"]]
    tags = {}
    if releases:
        for t in fetch(root + "/tags"):
            if t["name"] in tags:
                raise ValueError("duplicate tag")
            tags[t["name"]] = t["commit"]["sha"]
    for r in releases:
        if len(r["assets"]) >= 30:
            r["assets"] = fetch(root + "/releases/" + str(int(r["id"])) + "/assets")
    current = snapshot(releases, tags)
    changes = delta(old, current)
    status = ("BLOCKED" if changes["removed"] or changes["changed"] else
              "DEGRADED" if changes["added"] else "UNCHANGED")
    result = dict(status=status, changes=changes, identities=current)
    try:
        result["intake"] = reviewed_intake(name, rid, releases, tags, changes)
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        result.update(status="BLOCKED", intakeError=type(error).__name__)
    return result


def main(dest):
    scope = json.loads((ROOT / "policy/observation-scope.json").read_bytes())
    frozen = json.loads((ROOT / "policy/release-identities.json").read_bytes())
    if set(frozen) != {str(rid) for rid in scope.values()}:
        raise ValueError("inventory scope changed")

    def observe(item):
        name, rid = item
        try:
            result = collect(name, rid, frozen[str(rid)])
        except (KeyError, ValueError, TypeError, OSError, RuntimeError, subprocess.SubprocessError) as error:
            result = dict(status="UNKNOWN", reason=type(error).__name__)
        return str(rid), result

    with ThreadPoolExecutor(max_workers=3) as pool:
        reports = dict(pool.map(observe, scope.items()))
    dest.write_text(json.dumps(dict(version=VERSION, observed=datetime.now(timezone.utc).isoformat(),
                                    repositories=reports), sort_keys=True), encoding="utf8")
    for rid, report in reports.items():
        if report["status"] != "UNCHANGED":
            print(f"::warning::Release metadata {rid} {report['status']}")
    return int(any(r["status"] in {"BLOCKED", "UNKNOWN"} for r in reports.values()))


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
