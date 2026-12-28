"""Read-only weekly sample of actual public attachments. Never marks a release approved."""
import datetime
import json
from pathlib import Path
import re
import subprocess
import sys

from license_release import probe


def api(endpoint):
    return json.loads(subprocess.check_output(["gh", "api", endpoint], timeout=20,
                                              stderr=subprocess.DEVNULL))


def select(assets, week):
    choices = [a for a in assets if a["name"].lower().endswith(
        (".apk", ".zip", ".xpi", ".tgz", ".tar.gz", ".exe", ".msi", ".nupkg"))]
    choices.sort(key=lambda a: (-a["download_count"], a["id"]))
    return choices[week % len(choices)] if choices else None


def observe(name, repo_id, week):
    root = "repos/styayur/" + name
    repo = api(root)
    if (repo["id"] != repo_id or repo["private"] is not False or repo["visibility"] != "public"
            or repo["full_name"] != "styayur/" + name):
        raise ValueError("scope changed")
    releases = api(root + "/releases?per_page=20")
    stable = [r for r in releases if not r["draft"] and not r["prerelease"]]
    if not stable:
        return {"state": "NO_STABLE_IN_WINDOW"}
    release = max(stable, key=lambda r: r["published_at"])
    asset = select(release["assets"], week)
    if not asset:
        return {"state": "NO_SUPPORTED_ATTACHMENT"}
    digest = asset.get("digest") or ""
    result = dict(assetId=asset["id"], releaseId=release["id"], origin="UNCHECKED")
    if not re.fullmatch("sha256:[0-9a-f]{64}", digest):
        return dict(result, state="NO_DIGEST")
    data = dict(tag=release["tag_name"], draft=False,
                assets=[[asset["name"], asset["size"], digest]])
    result["archive"] = probe(name, data, 64 * 1024**2)[asset["name"]]
    try:
        rows = api(root + "/attestations/" + digest)["attestations"]
        result["origin"] = "PRESENT_UNVERIFIED" if rows else "MISSING"
    except (KeyError, ValueError, subprocess.SubprocessError):
        result["origin"] = "UNAVAILABLE"
    return dict(result, state="OBSERVED", digest=digest)


def main(output):
    scope = json.loads(Path("policy/observation-scope.json").read_bytes())
    week = datetime.date.today().toordinal() // 7
    report = {}
    for i, (name, rid) in enumerate(sorted(scope.items())):
        if i % 6 != week % 6:
            continue
        if name == "musical-spinningtop":
            report[str(rid)] = {"state": "MEDIA_REVIEW"}
            continue
        try:
            report[str(rid)] = observe(name, rid, week // 6)
        except (KeyError, ValueError, OSError, subprocess.SubprocessError):
            report[str(rid)] = {"state": "UNAVAILABLE"}
    output.write_text(json.dumps(report, indent=2), encoding="utf8")
    print("Release observations by registered repository ID", json.dumps(report))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
