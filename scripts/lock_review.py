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
    ("vextessera", "1fa231698c10bdd7873de88c7a4495f4e27b7668"): (
        "a30335f19e9c460c9dedaf44af4de131fef67453",
        "14c2bd731b12e9b6f9eaea0c4cf08a13f71bf14df3d9cef8057519dd6a79426a",
        "4e7cf418f9099332342ef6f9fcef69b03be38c166bceeba83a791554992c578e",
        "3b76ad175631d6ef5a904259fb36be3459e2543f60fdce2b5c8b2d42895e5f5a",
    ),
    ("ripple", "a87d239a5e1a16f1b7725327b3269e48e7df41e9"): (
        "199f8704dd5229bb5f915cf6a367e3dfad4295a1",
        "f17a6976f7f1104c62aae972ac0aa382b73dd90de18900d41b36d972872c0a35",
        "ebb62c04ca1d16504f274d15161e901d7771f211df8d3d7f815fb2c4fcd6bc4d",
        "3b76ad175631d6ef5a904259fb36be3459e2543f60fdce2b5c8b2d42895e5f5a",
    ),
    ("ogleans", "7bd37d4e3f0def32a2b9eda78c112af50fafea7c"): (
        "6cd078057b0e12e0ee334d3986b0cd8ad701667b",
        "e1053c4c486f6fabd6b81d7a1cf1d5096a663081995b09d8095f23085c209934",
        "0eb80696b4129ce04265459da12d46a2c68bd7d0bff1895bac22be279b813302",
        "70082ffd3882c9e92064a0428008666fbbb29425f85ba168b619542a88d94b0e",
    ),
    ("AnamaAura", "ef123e9b54c1282622dd22029ef70a904ecc8b6f"): (
        "36101a3edbec51cc962926265e1d73cfbffafac1",
        "9c45791060c6be78306d548411d03fc88ba3af899652a09c8ec84d5291e36a3a",
        "60e393d45df0f722e5ef233f752da168edd570e5af5ad637adff2643591f7951",
        "e4b1d32abaa23115a20a428b48a06638bcbcfb8e003b558fd3d28b9154c9abb2",
    ),
    ("wumen", "52c39e2e103522ed9e1077e66ac5e3ade63a262b"): (
        "e1cd90846db8713a690c71f6b428febb17f1fca5",
        "87786977303972339a85fb97a04af68bfe243757f41178919d2fae59e4bc44f2",
        "45f8f05e172d6d348bf93baba756f1a588cdf71180f898bb02868fb55967cf17",
        "40082d2f2621b90e73cae5b3f996e9eccebf386e45b12249d5bd942157c3b806",
    ),
    ("fitimart", "67be133b744dd5bc14dcc2cdaf816c827a297e91"): (
        "f1c195719b40d9ce1c0c9a3841b2f8480011ca40",
        "416565f65ad32debf1ab0c31fcde88e38da142ddbe95184ff1429830fe98cfcb",
        "61ebcddd723553c18219bae1174135d5b1d35224c02c34980c3b728a30cb1f54",
        "3b76ad175631d6ef5a904259fb36be3459e2543f60fdce2b5c8b2d42895e5f5a",
    ),
    ("trucli", "ece966489173ade818471329954858c7acf39061"): (
        "280af867803f586f4629aa4efd3b55be3200a320",
        "d9d59f9f424db71be077854c272c0ef9ac955dc4bd18fa8662ce8e4c77a28f00",
        "d4e02c9e68e1e5810c029b38bbe13cfa3a3485918bdc480c99515b87509fce9f",
        "fc849181d9123163da80113d9324023c6af2f76aaee8f660b0e95c693750360e",
    ),
    ("publishing-workbench", "c61b126c143e9691bd85a19163264714e40d0066"): (
        "128d77f3f4a530050d7bd1c4564e7f6625eaf6e3",
        "aa1543f4893ff203a4b9a1d32962a77640dee17c55e9549680208e2de8144836",
        "59896cf2da21fb34de3e5f522daa8583de3d290d7ed77177294c12be4a77c4c9",
        "3b76ad175631d6ef5a904259fb36be3459e2543f60fdce2b5c8b2d42895e5f5a",
    ),
    ("gitpad-plus", "702ca61db38226df4a3ef8e8bab73fd8ca96e353"): (
        "8881431e3a4ceb19b86b2f01443a03b5f7195387",
        "c0d01bb440006dcdd2e79ad17902433041ab116d86c0f14ca78ef48fe36cf3a2",
        "bd6dcb6ebb6da9b932778e1dc6ecce7122b688ac740f256f4d017c31a705ddc8",
        "8aa792fffc15750408b386f4247c0ec5c2dd1c0f1983f95fa566908279062f2f",
    ),
    ("Ergondesu", "57183ffdf31b3e6913bd298b8b53a06aef777ee0"): (
        "87a1d054bd4862880e33994920a4203bc66639f7",
        "6e2d322f162f6af7cd18f55c8a8a7f00183217c423f36ae1444a83770e7dd9c0",
        "443e3032077b2cc18ce1f1b8b33bd233c730d3e814808fae935354327e897ca0",
        "c9a14a5a125987be3931ba29a528c87779a9dde0b77aa85c7656a41078b97226",
    ),
    ("glyphibe", "5fb15890e41f81128773ea83fe09202d1a139b3d"): (
        "7d652d5923d2453b292849a9f1cfa423ea295801",
        "89d43b5540a8c0d3495e4837a8a738ddba66c277e796fbe47a7fce5b87271ea8",
        "a3c97c955c27851f3292ea39e3f5b9a806ae069cd914a5575612a71afb110c42",
        "0e962577a0e44d451936368fcba9c3cbb53808b5085d549b16020660dd3c22ba",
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
    pnpm = review.get("pnpm")
    if pnpm is not None:
        subjects = dict(packages=entries, pnpm=pnpm)
    if name == "calligra":
        subjects = dict(packages=entries, runtime=review.get("runtime"))
    require(matches(name, before, after) and digest(subjects) == REVIEWS[name, after["head"]][3])
    if name == "OPin":
        require(not entries and len(change["added"]) == len(change["removed"]) == 1)
        require(all(change[k][0][:2] == ["uv.lock", "opportunity-index"] for k in ("added", "removed")))
        return
    require(entries)
    allowed = {"package-lock.json", "tests/fixture/package-lock.json", "apps/web/package-lock.json"}
    if pnpm is not None:
        # The general scan records lock objects, not a resolved pnpm component inventory.
        path = pnpm["lock"]
        require(path in {"pnpm-lock.yaml", "apps/desktop/pnpm-lock.yaml"})
        require(path in before["limitations"] and path in after["limitations"])
        require(change["changed"] == ["locks"] and not change["added"] and not change["removed"])
        require(before["locks"][path] != after["locks"][path] and all(p["use"] == "build" for p in entries))
        require(len({p["name"] for p in entries}) == len(entries))
        allowed = {path}
    else:
        require(Counter(tuple(r[:3]) for r in change["added"]) ==
                Counter((p["lock"], p["name"], p["version"]) for p in entries))
        if name in {"AnamaAura", "glyphibe"}:
            allowed.add("apps/desktop/package-lock.json")
        if name == "glyphibe":
            allowed.add("apps/extension/package-lock.json")
    for p in entries:
        package, version = p["name"], p["version"]
        require(re.fullmatch(r"(?:@[a-z0-9_-]+/)?[a-z0-9_.-]+", package))
        require(re.fullmatch(r"\d+\.\d+\.\d+", version))
        require(p["lock"] in allowed)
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


def verify_pnpm(repo, before, after, review, folder, read):
    """Verify each document, exact workspace objects and every new registry resolution."""
    import yaml

    pins = review["pnpm"]
    path = pins["lock"]
    workspace = path.removesuffix("pnpm-lock.yaml") + "pnpm-workspace.yaml"
    documents = []
    for revision, key in ((before, "workspaceBefore"), (after, "workspaceAfter")):
        obj = revision["head"] + ":" + workspace
        require(git(repo, "rev-parse", obj).decode().strip() == pins[key])
        docs = list(yaml.safe_load_all(read(revision, path)))
        require(len(docs) == pins["documents"] and len(docs) in {1, 2})
        documents.append(docs)
    old, new = documents
    require(old[:-1] == new[:-1])
    prior, target = old[-1], new[-1]
    require(prior["lockfileVersion"] == target["lockfileVersion"] == "9.0")
    require(prior["importers"] == target["importers"])
    old_packages, packages = prior["packages"], target["packages"]
    require(all(packages[k] == old_packages[k] for k in packages.keys() & old_packages.keys()))
    entries = {p["name"] + "@" + p["version"]: p for p in review["packages"]}
    require(entries.keys() == packages.keys() - old_packages.keys())
    for key, package in entries.items():
        require(packages[key]["resolution"] == {"integrity": package["integrity"]})
        require(key in target["snapshots"])
        filename = package["name"].replace("/", "+") + "-" + package["version"] + ".tgz"
        inspect(folder / filename, package)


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
    if "pnpm" in review:
        return verify_pnpm(repo, before, after, review, folder, read)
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
    # Separate desktop and extension locks can contain the same package.
    packages = {(p["lock"], p["name"], p["version"]): p for p in review["packages"]}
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
            manifests[path, p["name"], p["version"]] = inspect(folder / filename, p)
    for key, p in packages.items():
        if p.get("noticeFrom"):
            parent = p["lock"], p["noticeFrom"], p["version"]
            require(p["noticeFrom"] == "@biomejs/biome" and packages[parent]["notices"] == p["notices"])
            require(manifests[parent]["optionalDependencies"][p["name"]] == p["version"])
            require(manifests[parent]["repository"] == manifests[key]["repository"])
