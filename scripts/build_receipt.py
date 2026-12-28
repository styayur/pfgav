"""Bind a tested directory to workflow identity and dependency inputs. Never run payload code."""
from hashlib import file_digest
import json
import os
from pathlib import Path
import platform
import re
import sys
import tomllib
import unicodedata

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "actions/distribution-inventory"))
from inventory import checked, inventory, MAX_BYTES, MAX_FILES, write


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def lock_components(path):
    if path.name == "package-lock.json":
        entries = json.loads(path.read_bytes())["packages"]
        for key, dep in entries.items():
            if key and dep.get("version"):
                yield dep.get("name") or key.split("node_modules/")[-1], dep["version"], dep.get("license"), dep.get("dev")
    elif path.name == "Cargo.lock":
        for dep in tomllib.loads(path.read_text(encoding="utf8"))["package"]:
            yield dep["name"], dep["version"], None, None


def receipt(workspace, directory, inputs, build):
    root = workspace / checked(directory)
    if not root.is_dir() or root.resolve() != root or workspace not in root.parents:
        raise ValueError("bad staging root")
    locks = {}
    components = []
    for key in inputs.splitlines():
        path = workspace / checked(key.strip())
        if (not path.is_file() or path.resolve() != path or workspace not in path.parents
                or not 0 < path.stat().st_size <= 32000000 or key in locks):
            raise ValueError("invalid input")
        locks[key] = digest(path)
        for name, version, license_id, dev in lock_components(path):
            item = dict(type="library", name=name, version=version, properties=[
                dict(name="portfolio:input", value=key),
                dict(name="portfolio:development", value=str(dev) if dev is not None else "UNKNOWN")])
            if isinstance(license_id, str) and license_id.strip():
                item["licenses"] = [dict(license=dict(name=license_id))]
            components.append(item)
        if locks[key] != digest(path):
            raise ValueError("changed lock")
    if not locks:
        raise ValueError("missing build inputs")
    files, names, size = [], set(), 0
    for path in root.rglob("*"):
        key = checked(path.relative_to(root).as_posix())
        folded = unicodedata.normalize("NFC", key).casefold()
        if path.is_symlink() or path.resolve() != path or folded in names or len(names) >= MAX_FILES:
            raise ValueError("ambiguous path")
        names.add(folded)
        if path.is_dir():
            continue
        if not path.is_file():
            raise ValueError("special file")
        size += path.stat().st_size
        if size > MAX_BYTES:
            raise ValueError("payload budget")
        entry = dict(path=key, size=path.stat().st_size, sha256=digest(path))
        if path.name.lower().endswith((".zip", ".tgz", ".tar.gz", ".whl", ".crate", ".xpi")):
            bom = inventory(path)
            if entry["sha256"] != bom["metadata"]["component"]["hashes"][0]["content"]:
                raise ValueError("archive changed")
            entry["members"] = bom["components"]
        files.append(entry)
    if not files:
        raise ValueError("empty candidate")
    files.sort(key=lambda f: f["path"])
    return dict(version=1, build=build, inputs=locks, files=files, python=platform.python_version(),
                noticeCandidates=[f["path"] for f in files if re.search("license|notice|copying", f["path"], re.I)],
                distributionComponents="UNKNOWN", inputBom=dict(
                    bomFormat="CycloneDX", specVersion="1.6", version=1,
                    compositions=[dict(aggregate="incomplete")], components=components))


if __name__ == "__main__":
    env = os.environ
    build = {k: env["GITHUB_" + k] for k in
             ("REPOSITORY_ID", "SHA", "REF", "WORKFLOW_REF", "RUN_ID", "RUN_ATTEMPT", "EVENT_NAME")}
    data = receipt(Path(env["GITHUB_WORKSPACE"]).resolve(), env["PAYLOAD"], env["LOCKS"], build)
    path = Path(env["RUNNER_TEMP"]) / "build-receipt.json"
    with path.open("xb") as stream:
        stream.write(json.dumps(data, sort_keys=True, separators=(",", ":")).encode())
    print(len(data["files"]), "files bound to", build["SHA"], digest(path))
