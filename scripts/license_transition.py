# SPDX-License-Identifier: AGPL-3.0-only
"""Append verified input changes to the immutable pre-Consolidation registry."""
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import re
import tarfile
import tomllib

from license_audit import POLICY, ROOT, digest, fingerprints, load
from license_scan import git, scan
import npm_transition
import lock_review

EVIDENCE = ROOT / "evidence/licensing"
TRANSITIONS = EVIDENCE / "transitions"
# SHA-256 over the sorted map of admitted name -> original gzip SHA-256 at v0.2.0.
ANCHOR = "93701ca38ce0fdf09952ba70361101b90fa7d2ff6fd90a79b10ccfc5c2a2f45c"


def sha(data):
    return hashlib.sha256(data).hexdigest()


# Only the live repository names changed. Keep all signed-off evidence under
# its original name and make a reused name or a different repository fail shut.
RENAMES = {
    "cangeq": (1378504882, "whinset"),
    "suseng": (1409472340, "publishing-workbench"),
}


def historical_scope(live):
    scope = dict(live)
    for current, (rid, original) in RENAMES.items():
        if scope.pop(current, None) != rid or original in scope:
            raise ValueError("repository rename does not match the reviewed ID")
        scope[original] = rid
    if len(set(scope.values())) != len(scope):
        raise ValueError("duplicate repository ID")
    return scope


def verify_anchor(scope):
    scope = historical_scope(scope)
    if digest({k: sha((EVIDENCE / (k + ".json.gz")).read_bytes()) for k in scope}) != ANCHOR:
        raise ValueError("legacy record or scope changed; a new admission requires separate review")


def delta(name, previous, current):
    if current.get("scopeErrors") or current["head"] == "0" * 40 or not re.fullmatch("[a-f0-9]{40}", current["head"]):
        raise ValueError("file grants or target revision unverified")
    before, after = fingerprints(previous), fingerprints(current)
    changed = sorted(k for k in before if before[k] != after[k])
    if not changed:
        raise ValueError("empty input change")
    old, new = (Counter(map(tuple, r["dependencies"])) for r in (previous, current))
    npm = any(row[0] == "package-lock.json" for row in (new - old))
    metadata = {}
    if lock_review.matches(name, previous, current):
        metadata["lockRevision"] = True
    elif any(path.endswith("pnpm-lock.yaml") and previous["locks"].get(path) != current["locks"].get(path)
             for path in previous["locks"].keys() | current["locks"].keys()):
        raise ValueError("pnpm changes require an exact lock review")
    elif npm:
        # The direct-addition resolver cannot authorize a replaced lock entry.
        if old - new:
            raise ValueError("npm replacements require an exact lock review")
        metadata["npm"] = list(map(list, npm_transition.additions(previous, current)))
    elif any(row[0] != "Cargo.lock" for row in (new - old)):
        raise ValueError("unsupported dependency source")
    elif ([row for row in current["declared"] if not row[0].endswith("Cargo.toml")] !=
            [row for row in previous["declared"] if not row[0].endswith("Cargo.toml")]):
        raise ValueError("new declarations require a supported resolver")
    scope = historical_scope(load(POLICY / "observation-scope.json"))
    return dict(**metadata, repository=name, repositoryId=scope[name],
                previous=previous["head"], target=current["head"],
                previousSha256=digest(previous), targetSha256=digest(current),
                changed=changed, added=list(map(list, (new - old).elements())),
                removed=list(map(list, (old - new).elements())))


def verify_review(name, previous, current, review):
    diff = delta(name, previous, current)
    if review["change"] != diff or review["decision"] != "ACCEPT_INPUTS_ONLY":
        raise ValueError("unreviewed change or release decision")
    for key in ("reviewer", "source", "ownership", "distribution", "compatibility", "limits"):
        if not isinstance(review[key], str) or not review[key].strip():
            raise ValueError("missing review: " + key)
    if "lockRevision" in diff:
        return lock_review.validate(diff, previous, current, review)
    if "npm" in diff:
        return npm_transition.validate(diff, current, review)
    packages = review["packages"]
    if Counter((p["lock"], p["name"], p["version"]) for p in packages) != Counter(
            tuple(row[:3]) for row in diff["added"]):
        raise ValueError("incomplete or duplicate package review")
    for p in packages:
        n, v = p["name"], p["version"]
        if (p["lock"] != "Cargo.lock" or not re.fullmatch(r"[a-zA-Z0-9_-]+", n)
                or not re.fullmatch(r"[0-9a-zA-Z.+-]+", v)
                or p["source"] != f"https://static.crates.io/crates/{n}/{n}-{v}.crate"
                or (p["declared"] not in {"MIT", "MIT/Apache-2.0", "MIT OR Apache-2.0"}
                    and (n, v, p["declared"], p["sha256"]) != (
                        "rustix", "1.1.7", "Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT",
                        "78fc28619c8989d5a51b5e9d2aa50debdfbb0ede0659b117f31a1bf800072f51"))
                or p["selected"] != "MIT" or not p["attribution"].strip()
                or p["use"] not in {"linked", "build", "other-target"}
                or p["compatible"] is not True or not p["notices"]
                or not all(re.fullmatch("[a-f0-9]{64}", v)
                           for v in [p["sha256"], *p["notices"].values()])):
            raise ValueError("unsupported package, choice or evidence")


def verify_crates(repo, before, after, packages, directory):
    """Read already downloaded packages as data. Never extract files or invoke Cargo."""
    if packages and directory is None:
        raise ValueError("downloaded archives and supplements required")
    def lock(source):
        raw = git(repo, "show", source["head"] + ":Cargo.lock")
        if git(repo, "rev-parse", source["head"] + ":Cargo.lock").decode().strip() != source["locks"]["Cargo.lock"]:
            raise ValueError("lock object mismatch")
        result = {}
        for item in tomllib.loads(raw.decode())["package"]:
            if "source" in item:
                key = item["name"], item["version"]
                if key in result or item["source"] != "registry+https://github.com/rust-lang/crates.io-index":
                    raise ValueError("ambiguous or external registry")
                result[key] = item["checksum"]
        return result

    old, new = lock(before), lock(after)
    if any(old[k] != new[k] for k in old.keys() & new.keys()):
        raise ValueError("changed digest for existing version")
    if {(p["name"], p["version"]) for p in packages} != new.keys() - old.keys():
        raise ValueError("new crates differ from review")
    for p in packages:
        key = p["name"], p["version"]
        prefix = "-".join(key)
        path = directory / (prefix + ".crate")
        if new[key] != p["sha256"] or sha(path.read_bytes()) != new[key]:
            raise ValueError("package digest mismatch")
        with tarfile.open(path, "r:gz") as archive:
            def read(filename):
                entry = archive.getmember(prefix + "/" + filename)
                if not entry.isfile() or entry.size > 1_000_000:
                    raise ValueError("invalid notice or manifest")
                return archive.extractfile(entry).read()

            metadata = tomllib.loads(read("Cargo.toml").decode())["package"]
            if any(p[k] != metadata[m] for k, m in (("name", "name"), ("version", "version"),
                                                    ("repository", "repository"), ("declared", "license"))):
                raise ValueError("crate metadata mismatch")
            files = {m.name.split("/", 1)[1] for m in archive if m.name.startswith(prefix + "/")
                     and re.fullmatch(r"(?i)(license|licence|copying|copyright|notice|unlicense)[^/]*",
                                      m.name.split("/", 1)[1])}
            actual = {file: sha(read(file)) for file in files}
            for file, url in p["supplement"].items():
                commit = json.loads(read(".cargo_vcs_info.json"))["git"]["sha1"]
                base = p["repository"].removeprefix("https://github.com/")
                if (url != f"https://raw.githubusercontent.com/{base}/{commit}/LICENSE"
                        or not re.fullmatch("[A-Za-z0-9_.-]+", file) or file in actual):
                    raise ValueError("unbound supplemental notice")
                data = (directory / file).read_bytes()
                path = "security/notices/" + file
                if p["use"] != "other-target" and git(repo, "show", after["head"] + ":" + path) != data:
                    raise ValueError("supplement differs from shipping input")
                actual[file] = sha(data)
            if actual != p["notices"]:
                raise ValueError("notice inventory mismatch")


def reviewed(record, *, repo=None, packages=None):
    """Replay the ordered chain, preserving the original host metadata and history."""
    name = record["repository"]["name"]
    current = record.get("reviewedInputs", record["source"])
    folder = TRANSITIONS / name
    if folder.exists():
        for i, path in enumerate(sorted(folder.glob("*.json")), 1):
            if path.name != f"{i:04d}.json":
                raise ValueError("non-contiguous input reviews")
            review = load(path)
            with gzip.open(path.with_suffix(".json.gz"), "rt", encoding="utf8") as f:
                receipt = json.load(f)
            if digest(review) != receipt["reviewSha256"]:
                raise ValueError("altered review evidence")
            candidate = receipt["snapshot"]
            verify_review(name, current, candidate, review)
            if repo is not None:
                verify_inputs(repo, current, candidate, review, packages)
            current = candidate
        if len(list(folder.glob("*.json.gz"))) != len(list(folder.glob("*.json"))):
            raise ValueError("unpaired input review")
    return current


def verify_inputs(repo, previous, current, review, packages):
    if "lockRevision" in review["change"]:
        return lock_review.verify(repo, previous, current, review, packages)
    if "npm" in review["change"]:
        return npm_transition.verify(repo, previous, current, review, packages)
    if previous["locks"].get("Cargo.lock") != current["locks"].get("Cargo.lock") or review["packages"]:
        verify_crates(repo, previous, current, review["packages"], packages)


def update(name, repo, revision, review=None, packages=None, recheck=False):
    scope = load(POLICY / "observation-scope.json")
    verify_anchor(scope)
    if name not in scope or not re.fullmatch("[a-f0-9]{40}", revision):
        raise ValueError("admitted repository and full Git revision required")
    remote = git(repo, "remote", "get-url", "origin").decode().strip().removesuffix(".git")
    if remote not in {f"https://github.com/styayur/{name}", f"git@github.com:styayur/{name}"}:
        raise ValueError("unexpected source remote")
    if name in RENAMES:
        name = RENAMES[name][1]
    with gzip.open(EVIDENCE / (name + ".json.gz"), "rt", encoding="utf8") as f:
        previous = reviewed(json.load(f), repo=repo if recheck else None, packages=packages)
    current = scan(repo, revision)
    if recheck:
        if (fingerprints(current) != fingerprints(previous) or current.get("scopeErrors")
                or (name != "pfgav" and current["head"] != previous["head"])):
            raise ValueError("current input mismatch")
        return dict(verified=revision, reviewed=previous["head"])
    if review is None:
        return delta(name, previous, current)
    verify_review(name, previous, current, review)
    verify_inputs(repo, previous, current, review, packages)
    folder = TRANSITIONS / name
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{len(list(folder.glob('*.json'))) + 1:04d}.json"
    with path.open("x", encoding="utf8", newline="\n") as out:
        json.dump(review, out, indent=2, ensure_ascii=False, sort_keys=True)
        out.write("\n")
    with path.with_suffix(".json.gz").open("xb") as out:
        receipt = dict(snapshot=current, reviewSha256=digest(review))
        out.write(gzip.compress(json.dumps(receipt, sort_keys=True).encode(), mtime=0))
    return str(path)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name")
    parser.add_argument("repo", type=Path)
    parser.add_argument("revision")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--append", type=Path, help="independently reviewed JSON")
    mode.add_argument("--recheck", action="store_true", help="replay archives and compare Git inputs")
    parser.add_argument("--packages", type=Path, help="directory of pinned archives and notice supplements")
    args = parser.parse_args()
    print(json.dumps(update(args.name, args.repo, args.revision,
                            load(args.append) if args.append else None, args.packages, args.recheck), indent=2))
