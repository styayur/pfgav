"""Read-only producer gate. Local candidate checks cannot authorize publication."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "actions/distribution-inventory"))
from inventory import inventory
from release_intake import fetch
from verify_subjects import verify

ARCHIVES = (".zip", ".jar", ".apk", ".whl", ".xpi", ".tar.gz", ".tgz", ".crate")


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def subjects(folder, sums):
    files = sorted(folder.iterdir())
    require(2 <= len(files) <= 50, "empty or excessive payload")
    names = set()
    rows = []
    for path in files:
        name = path.name
        require(re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9._+-]*", name)
                and name.casefold() not in names and path.is_file() and not path.is_symlink()
                and 0 < path.stat().st_size <= 1024**3, "ambiguous release entry")
        names.add(name.casefold())
        rows.append(dict(name=name, id=name, size=path.stat().st_size, sha256=digest(path)))
    require(sums in {s["name"] for s in rows} and (folder / sums).stat().st_size <= 20000,
            "invalid checksum file")
    declared = {}
    for line in (folder / sums).read_text(encoding="utf-8-sig").splitlines():
        match = re.fullmatch(r"([0-9a-fA-F]{64}) [ *](.+)", line)
        require(match and match[2] not in declared, "invalid or duplicate checksum")
        declared[match[2]] = match[1].lower()
    require(declared == {s["name"]: s["sha256"] for s in rows if s["name"] != sums},
            "checksum coverage mismatch")
    for row in rows:
        if row["name"].lower().endswith(ARCHIVES):
            bom = inventory(folder / row["name"])
            require(bom["metadata"]["component"]["hashes"][0]["content"] == row["sha256"],
                    "archive changed")
            row["members"] = len(bom["components"])
    return rows


def identity(env, scope, workflow):
    repo = env["GITHUB_REPOSITORY"]
    rid = int(env["GITHUB_REPOSITORY_ID"])
    ref = env["GITHUB_REF"]
    require(repo.startswith("styayur/") and scope.get(repo[8:]) == rid
            and env["GITHUB_REPOSITORY_OWNER_ID"] == "324560549", "repository identity")
    require(re.fullmatch(r"refs/tags/v[0-9][A-Za-z0-9._+-]*", ref)
            and re.fullmatch("[0-9a-f]{40}", env["GITHUB_SHA"])
            and env["GITHUB_EVENT_NAME"] in {"push", "workflow_dispatch"}, "release identity")
    path = ".github/workflows/" + workflow
    require(re.fullmatch(r"[\w-]+\.ya?ml", workflow)
            and env["GITHUB_WORKFLOW_REF"] == f"{repo}/{path}@{ref}", "unexpected workflow")
    return dict(repo=repo[8:], repositoryId=rid, tag=ref[10:], workflow=path, commit=env["GITHUB_SHA"],
                event=env["GITHUB_EVENT_NAME"], run=int(env["GITHUB_RUN_ID"]),
                attempt=int(env["GITHUB_RUN_ATTEMPT"]))


def api(path):
    return json.loads(subprocess.check_output(["gh", "api", path], timeout=45))


def gate(folder, sums, phase, record):
    rows = subjects(folder, sums)
    if phase == "candidate":
        return rows
    require(phase in {"preflight", "published"}, "invalid phase")
    repo = "styayur/" + record["repo"]
    tag = record["tag"]
    root = "repos/" + repo
    require(api(f"{root}/commits/refs/tags/{tag}")["sha"] == record["commit"], "tag moved")
    if phase == "published":
        release = api(f"{root}/releases/tags/{tag}")
        require(release["tag_name"] == tag and not release["draft"], "unpublished")
        assets = api(f"{root}/releases/{int(release['id'])}/assets?per_page=100")
        require(len(assets) == len(rows) and {a["name"]: (a["size"], a["digest"]) for a in assets}
                == {s["name"]: (s["size"], "sha256:" + s["sha256"]) for s in rows},
                "published assets differ")
    with tempfile.TemporaryDirectory() as tmp:
        for row in rows:
            path = folder / row["name"]
            if phase == "published":
                path = Path(tmp) / row["name"]
                url = f"https://github.com/{repo}/releases/download/{tag}/" + quote(path.name)
                fetch(url, path, row["size"])
            verify(path, record, row)
    require(rows == subjects(folder, sums), "candidate changed during verification")
    return rows


if __name__ == "__main__":
    env = os.environ
    workspace = Path(env["GITHUB_WORKSPACE"]).resolve()
    folder = workspace / env["PAYLOAD"]
    require(folder.resolve() == folder and workspace in folder.parents, "external payload")
    phase = env["PHASE"]
    scope = json.loads((ROOT / "policy/observation-scope.json").read_bytes())
    record = None if phase == "candidate" else identity(env, scope, env["PRODUCER"])
    rows = gate(folder, env["SUMS"], phase, record)
    print(json.dumps(dict(phase=phase, build=record, subjects=rows), sort_keys=True))
