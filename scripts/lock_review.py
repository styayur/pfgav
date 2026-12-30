# SPDX-License-Identifier: AGPL-3.0-only
"""Replay the bounded December lock updates. No future object is admitted by this table."""
import base64
from collections import Counter
from hashlib import sha256, sha512
import json
import re
import tarfile
import tomllib
import zipfile

from license_audit import digest
from license_scan import git


# The repository and exact replacement commit identify one receipt.
# Store its predecessor, both input digests and the reviewed package digest.
REVIEWS = {
    ("OPin", "a1b82668b17eb7686c932880f3575a89f90afcc0"): (
        "6e6b1b952635cb4fe22755ab15c19c633679e2bb",
        "0d681d406d1ae5c365b1431fb791adb163c5c787a61d866e933b337c6a343a96",
        "c92c0d571440d04d724196da708f409c422ab88b53da13b97f2faa9430938ce2",
        "4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945",
    ),
    ("Caligura", "4ba54f84daeae08843b42c3225c83880d3445173"): (
        "d07ac1b5eb85b583117e0855a576933ca4d43205",
        "611d174aea21b9ea855bdfe3d79b7b0d78825ef67d7cc6cf26677df74304461d",
        "9bff3c68dd65ebadff1ef1c8b92e2f58dcabeb29c10607732d0188d57c1b2b60",
        "4773aef7fb999e005c6f1b9260caf3540792c2e0cefe280879551861549eb66f",
    ),
    ("matsh", "b279de434459b9576339d44c0dfbd96a4bcd86ae"): (
        "d79598d8cced75e58f527e8dbce0c7c4f142dea1",
        "ad3f20e8ff3752aa73b5dc5dd9436d8c59494e8e23c0e6ddde8ecfa740b7e569",
        "d143e3d62789b8d6e10c5077af7edf965208d8f25d83c8d66bbfe1eb46591ce9",
        "6bff25573d0280c9932e7dd9a1f79c5efc8b675042a6460e0dc1fbe0d9d7e049",
    ),
    ("chat-exportable", "d151597bf1a422258d83bcdf7e6ef5ba18ad7eee"): (
        "6b320c34423ebd2db1d0d599296554069bfcaf04",
        "a41fe708c4b8687e9748c716277bc0d5a3c8b062a9b8aed92d6898c6e67d28bf",
        "cb8792be7feadabd88806fc4453bf28d9cd4f809d9620b2b3a204cc892d093bc",
        "dbeeca23bd5c9a31860af99b77669f8775b2bbb6a4a588d7c6f22bb5d159f347",
    ),
    ("publishing-workbench", "128d77f3f4a530050d7bd1c4564e7f6625eaf6e3"): (
        "c1b1019dd97d4a9bc4d3793512e4052c1e5f5dc1",
        "57ebe8369e68353117e384c965be2353ae060a9361ef6306d42f0d18dd51695e",
        "aa1543f4893ff203a4b9a1d32962a77640dee17c55e9549680208e2de8144836",
        "cb58882a541ce40e3ccdb922e3881cf3abf9f86e315581241dfc6e21d4b4f237",
    ),
    ("calligra", "a4abe9488e8f536daaf2146949782fcd560ca65b"): (
        "4476bc1abf283c0f65a2494f8936622cff0730f4",
        "ec803483f31281a2e221edfc7d8ce4deb0bafd92d07e26d90146f56af6365a06",
        "176377ee7815d8be563a92761e2427eb20f50bfb188888ab616e46b87f0427d3",
        "758777dccff9c0e1b8af9a047434b39912ad84263cd9bbd34d752ff0c4d5609f",
    ),
    ("chat-exportable", "4392bee0f36c58b4969d1d089b4a2a0e45e3f08a"): (
        "d151597bf1a422258d83bcdf7e6ef5ba18ad7eee",
        "cb8792be7feadabd88806fc4453bf28d9cd4f809d9620b2b3a204cc892d093bc",
        "3159be49d25b09d3fe4ba591925607739537e3ea5fb314446d209b962f5ab1a3",
        "70f978699b39f551fa042c9a3650bed9b2c0fbd34cbaa122e697a30253825592",
    ),
}


def require(value):
    if not value:
        raise ValueError("unverified lock revision")


def matches(name, before, after):
    pin = REVIEWS.get((name, after["head"]))
    return bool(pin and (before["head"], digest(before), digest(after)) == pin[:3])


def validate(change, before, after, review):
    name = change["repository"]
    entries = review["packages"]
    subjects = entries
    if name == "calligra":
        subjects = dict(packages=entries, runtime=review.get("runtime"))
    require(matches(name, before, after) and digest(subjects) == REVIEWS[name, after["head"]][3])
    if name == "OPin":
        require(not entries and len(change["added"]) == len(change["removed"]) == 1)
        require(all(change[k][0][:2] == ["uv.lock", "opportunity-index"] for k in ("added", "removed")))
        return
    require(bool(entries) and Counter(tuple(r[:3]) for r in change["added"]) ==
            Counter((p["lock"], p["name"], p["version"]) for p in entries))
    for p in entries:
        package, version = p["name"], p["version"]
        require(re.fullmatch(r"(?:@[a-z0-9_-]+/)?[a-z0-9_.-]+", package))
        require(re.fullmatch(r"\d+\.\d+\.\d+", version))
        require(p["lock"] in {"package-lock.json", "tests/fixture/package-lock.json", "apps/web/package-lock.json"})
        require(p["source"] == f"https://registry.npmjs.org/{package}/-/{package.split('/')[-1]}-{version}.tgz")
        require(p["compatible"] is True and p["attribution"].strip() and p["notices"])
        require(p["selected"] in p["declared"].split(" OR ") and p["use"] in {"build", "browser", "fixture"})
        require(all(re.fullmatch("[0-9a-f]{64}", h) for h in [p["sha256"], *p["notices"].values()]))
        require(re.fullmatch("sha512-[a-zA-Z0-9+/]{86}==", p["integrity"]))


def inspect(path, p):
    require(path.stat().st_size <= 120_000_000)
    raw = path.read_bytes()
    require(sha256(raw).hexdigest() == p["sha256"])
    require("sha512-" + base64.b64encode(sha512(raw).digest()).decode() == p["integrity"])
    root = "three" if p["name"] == "@types/three" else "package"
    with tarfile.open(path, "r:gz") as archive:
        seen = set()
        metadata = None
        notices = {}
        for entry in archive:
            require(entry.name not in seen and len(seen) < 25_000)
            seen.add(entry.name)
            if not entry.name.startswith(root + "/"):
                continue
            key = entry.name[len(root)+1:]
            if key == "package.json" or re.fullmatch(r"(?i)(?:licen[cs]e|copying|notice|copyright|unlicense)[^/]*", key):
                require(entry.isfile() and 0 < entry.size <= 8_000_000)
                body = archive.extractfile(entry).read()
                if key == "package.json":
                    metadata = json.loads(body)
                else:
                    notices[key] = sha256(body).hexdigest()
        require(metadata and [metadata[k] for k in ("name", "version", "license")] ==
                [p["name"], p["version"], p["declared"]])
        if p.get("noticeFrom"):
            require(not notices and p["name"].startswith("@biomejs/cli-") and p["use"] == "build")
        else:
            require(notices == p["notices"])
        return metadata


def verify(repo, before, after, review, folder):
    """Reopen exact lock and package objects. Never install, extract or run archive code."""
    validate(review["change"], before, after, review)

    def read(snapshot, path):
        obj = snapshot["head"] + ":" + path
        require(git(repo, "rev-parse", obj).decode().strip() == snapshot["locks"][path])
        return git(repo, "show", obj)

    if review["change"]["repository"] == "OPin":
        locks = []
        for snapshot in (before, after):
            lock = tomllib.loads(read(snapshot, "uv.lock").decode())
            manifest = tomllib.loads(read(snapshot, "pyproject.toml").decode())["project"]
            project, = (p for p in lock["package"] if p["name"] == manifest["name"])
            require(project["source"] == {"editable": "."} and manifest["name"] == "opportunity-index")
            require(project.pop("version") == manifest.pop("version"))
            locks.append((lock, manifest))
        require(locks[0] == locks[1])
        return

    require(folder is not None)
    if review["change"]["repository"] == "calligra":
        deps = tomllib.loads(read(after, "apps/api/pyproject.toml").decode())["project"]["dependencies"]
        lines = read(after, "apps/api/requirements.txt").decode().splitlines()
        for item in review["runtime"]:
            spec = item["name"] + "==" + item["version"]
            require(spec in deps and spec in lines)
            path = folder / item["filename"]
            require(path.stat().st_size <= 80_000_000 and sha256(path.read_bytes()).hexdigest() == item["sha256"])
            if path.suffix == ".whl":
                with zipfile.ZipFile(path) as wheel:
                    for filename, pin in item["notices"].items():
                        require(wheel.getinfo(filename).file_size <= 8_000_000)
                        require(sha256(wheel.read(filename)).hexdigest() == pin)
            else:
                with tarfile.open(path, "r:gz") as archive:
                    for filename, pin in item["notices"].items():
                        member = archive.getmember(filename)
                        require(member.isfile() and member.size <= 8_000_000)
                        require(sha256(archive.extractfile(member).read()).hexdigest() == pin)
    packages = {p["name"]: p for p in review["packages"]}
    manifests = {}
    for path in sorted({p["lock"] for p in packages.values()}):
        lock = json.loads(read(after, path))
        require(lock["lockfileVersion"] == 3)
        current = lock["packages"]
        root = json.loads(read(after, path.removesuffix("-lock.json") + ".json"))
        for field in ("name", "version", "dependencies", "devDependencies", "license"):
            require(root.get(field) == current[""].get(field))
        old = json.loads(read(before, path))["packages"] if path in before["locks"] else {}
        for key in old.keys() & current.keys():
            if key and old[key].get("integrity") and old[key].get("version") == current[key].get("version"):
                require(old[key]["integrity"] == current[key].get("integrity"))
        for p in packages.values():
            if p["lock"] != path:
                continue
            key = "node_modules/" + p["name"]
            candidates = [v for k, v in current.items() if (k == key or k.endswith("/" + key))
                          and v.get("version") == p["version"]]
            require(candidates)
            for v in candidates:
                require((v["resolved"], v["integrity"], v["license"]) == (p["source"], p["integrity"], p["declared"]))
                require(bool(v.get("dev")) == (p["use"] == "build"))
            filename = p["name"].replace("/", "+") + "-" + p["version"] + ".tgz"
            manifests[p["name"]] = inspect(folder / filename, p)
    for name, p in packages.items():
        if p.get("noticeFrom"):
            parent = p["noticeFrom"]
            require(parent == "@biomejs/biome" and packages[parent]["notices"] == p["notices"])
            require(manifests[parent]["optionalDependencies"][name] == p["version"])
            require(manifests[parent]["repository"] == manifests[name]["repository"])
