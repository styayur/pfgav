# SPDX-License-Identifier: AGPL-3.0-only
"""Verify only additive, fully pinned npm inputs. Never install or extract packages."""
import base64
from collections import Counter
from hashlib import sha256, sha512
import io
import json
import re
import tarfile
from zipfile import ZipFile

from license_scan import git


def require(ok):
    if not ok:
        raise ValueError("unverified npm transition")


def checksum(data):
    return sha256(data).hexdigest()


def additions(before, after):
    old, new = (Counter(map(tuple, item["declared"])) for item in (before, after))
    extra = list((new - old).elements())
    require(extra and not (old - new) and all(row[0] == "package.json" and row[3] in
            {"dependencies", "devDependencies"} for row in extra))
    require(not any(k in before["locks"] or k in after["locks"] for k in ("Cargo.lock", "yarn.lock", "pnpm-lock.yaml")))
    require(before["notices"]["LICENSE"] == after["notices"]["LICENSE"]
            and before["manifests"] == after["manifests"]
            and before["notices"].keys() <= after["notices"].keys())
    return extra


def expected(change, after):
    # Direct declarations may promote an already locked dependency.
    rows = list(change["added"])
    require(not change["removed"] and rows and all(row[0] == "package-lock.json" for row in rows))
    for _, name, version, group in change["npm"]:
        hits = [row for row in after["dependencies"] if row[:3] == ["package-lock.json", name, version]]
        require(len(hits) == 1 and (hits[0][4] == "dev") == (group == "devDependencies"))
        if hits[0] not in rows:
            rows.append(hits[0])
    require(len(set(r[1] for r in rows)) == len(rows))
    return rows


def validate(change, current, review):
    wanted = expected(change, current)
    require(len(wanted) == len(review["packages"]))
    for row, entry in zip(sorted(wanted), sorted(review["packages"], key=lambda p: p["name"])):
        lock, name, version, license_id, kind = row
        require(re.fullmatch(r"[a-z0-9][a-z0-9.-]*", name) and re.fullmatch(r"\d+\.\d+\.\d+", version))
        require([entry[k] for k in ("lock", "name", "version", "declared")] == [lock, name, version, license_id])
        require(entry["source"] == f"https://registry.npmjs.org/{name}/-/{name}-{version}.tgz")
        require(entry["selected"] == license_id and entry["attribution"].strip()
                and entry["compatible"] is True and entry["notices"])
        require(entry["use"] == ("build" if kind == "dev" else "cli" if name == "argparse" else "browser"))
        require(license_id in {"MIT", "BSD-2-Clause", "ISC"} or
                (name, version, license_id, entry["use"]) == ("argparse", "3.0.5", "PSF-2.0", "cli"))
        require(re.fullmatch(r"sha512-[a-zA-Z0-9+/]{86}==", entry["integrity"]))
        require(all(re.fullmatch("[a-f0-9]{64}", value) for value in
                    [entry["sha256"], *entry["notices"].values()]))
    require(set(review["bundles"]) == {"web", "chrome"})
    for item in review["bundles"].values():
        require(re.fullmatch(r"[\w.-]+\.zip", item["name"]) and re.fullmatch("[a-f0-9]{64}", item["sha256"]))


def inspect_archive(raw, entry):
    require(len(raw) <= 10_000_000 and checksum(raw) == entry["sha256"])
    require("sha512-" + base64.b64encode(sha512(raw).digest()).decode() == entry["integrity"])
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive:
        files = {}
        for item in archive:
            require(len(files) < 10000 and item.name not in files and item.size <= 8_000_000)
            files[item.name] = item

        def read(name):
            require(name in files and files[name].isfile())
            return archive.extractfile(files[name]).read()

        meta = json.loads(read("package/package.json"))
        require([meta[k] for k in ("name", "version", "license")] ==
                [entry[k] for k in ("name", "version", "declared")])
        notices = {name: read(name) for name in files if re.fullmatch(
            r"(?i)package/(?:licen[cs]e|notice|copying)(?:[-.][\w.-]+)?", name)}
        require({k: checksum(v) for k, v in notices.items()} == entry["notices"] and all(notices.values()))
        return list(notices.values())


def verify(repo, before, after, review, folder):
    """Recheck immutable Git objects, registry SRI, notices and archived browser bundles."""
    require(folder is not None)

    def read(snapshot, path):
        obj = snapshot["head"] + ":" + path
        oid = snapshot["locks"].get(path) or snapshot["notices"].get(path)
        require(oid and git(repo, "rev-parse", obj).decode().strip() == oid)
        return git(repo, "show", obj)

    def lock(snapshot):
        data = json.loads(read(snapshot, "package-lock.json"))
        require(data["lockfileVersion"] == 3)
        return data["packages"]

    old, new = lock(before), lock(after)
    require(all(new.get(path) == value for path, value in old.items() if path))
    require(new.keys() - old.keys() == {"node_modules/" + row[1] for row in review["change"]["added"]})
    manifest = json.loads(read(after, "package.json"))
    require(all(manifest[k] == new[""][k] for k in ("name", "version", "license", "dependencies", "devDependencies")))
    notice = read(after, "THIRD_PARTY_NOTICES.md")
    root = read(after, "LICENSE")
    texts = []
    for p in review["packages"]:
        entry = new["node_modules/" + p["name"]]
        require([entry[k] for k in ("version", "resolved", "integrity", "license")] ==
                [p[k] for k in ("version", "source", "integrity", "declared")])
        require(p["name"].encode() in notice and p["version"].encode() in notice)
        found = inspect_archive((folder / p["source"].split("/")[-1]).read_bytes(), p)
        if p["use"] == "browser":
            texts.extend(found)
    for host, item in review["bundles"].items():
        path = folder / item["name"]
        require(host in path.name and checksum(path.read_bytes()) == item["sha256"])
        with ZipFile(path) as z:
            require(len(z.namelist()) == len(set(z.namelist())) and
                    sum(f.file_size for f in z.infolist()) < 50_000_000)
            require(json.loads(z.read("build.json")) == dict(version=manifest["version"], commit=after["head"]))
            require(z.read("LICENSE.txt") == root)
            bundled = z.read("NOTICE.txt")
            require(texts and all(text.strip() and text.strip() in bundled for text in texts))
