"""Validate a local, independently acquired public release evidence bundle.

The statement must already have passed signature/issuer verification. This
offline consistency check cannot establish issuer identity or legal rights.
"""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import tarfile
import zipfile

from license_audit import POLICY, load
from license_gate import evaluate, verify_source
from license_scan import check


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def local(root, name):
    require(isinstance(name, str) and re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.+-]*", name),
            "invalid local evidence name")
    path = root / name
    require(path.is_file() and not path.is_symlink() and path.resolve().parent == root.resolve(),
            "missing or external evidence")
    return path


def sidecar(root, spec):
    path = local(root, spec["file"])
    require(sha256(path) == spec["sha256"], "sidecar digest mismatch")
    return load(path)


def notices(path, records):
    require(isinstance(records, list) and records, "missing notice list")
    expected = {r["path"]: r["sha256"] for r in records}
    require(len(expected) == len(records), "duplicate notice")
    seen = set()

    def compare(name, size, read):
        require(not name.startswith("/") and ".." not in PurePosixPath(name).parts
                and "\\" not in name and ":" not in name, "unsafe archive path")
        if name in expected:
            require(name not in seen and 0 < size <= 8_000_000, "duplicate or invalid notice")
            content = read()
            require(content.strip() and hashlib.sha256(content).hexdigest() == expected[name],
                    "notice bytes differ")
            seen.add(name)

    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as archive:
            for entry in archive.infolist():
                if not entry.is_dir():
                    require((entry.external_attr >> 16) & 0o170000 != 0o120000, "ZIP symlink")
                    compare(entry.filename, entry.file_size, lambda: archive.read(entry))
    else:
        with tarfile.open(path) as archive:
            for member in archive:
                require(member.isfile() or member.isdir(), "unsupported tar member")
                if member.isfile():
                    compare(member.name, member.size, lambda: archive.extractfile(member).read())
    require(seen == set(expected), "missing packaged notice")


def check_sbom(bom, doc, packages):
    # This profile accepts CycloneDX JSON with an explicit artifact subject.
    require(bom["bomFormat"] == "CycloneDX" and bom["specVersion"] in {"1.5", "1.6", "1.7"},
            "unsupported SBOM")
    subject = bom["metadata"]["component"]
    require(subject["name"] == doc["artifact"] and subject["version"] == doc["version"]
            and [h["content"] for h in subject["hashes"] if h["alg"] == "SHA-256"]
            == [doc["artifactSha256"]], "SBOM subject mismatch")
    rows = bom["components"]
    require(not any(r.get("components") for r in rows) and not subject.get("components"),
            "flatten nested components before review")
    components = {(r["name"], r["version"]) for r in rows}
    reviewed = [(r["name"], r["version"]) for r in packages if r["use"] in {"linked", "bundled"}]
    require(len(components) == len(rows) == len(reviewed) and components == set(reviewed),
            "component set mismatch or ambiguous name and version")


def check_statement(statement, doc, repo):
    require(statement["_type"] == "https://in-toto.io/Statement/v1"
            and statement["predicateType"] == "https://slsa.dev/provenance/v1",
            "expected SLSA provenance v1")
    require([s["digest"]["sha256"] for s in statement["subject"] if s["name"] == doc["artifact"]]
            == [doc["artifactSha256"]], "provenance subject mismatch")
    predicate = statement["predicate"]
    definition = predicate["buildDefinition"]
    workflow = definition["externalParameters"]["workflow"]
    require(workflow["repository"] == repo and workflow["path"] == doc["buildWorkflow"]
            and re.fullmatch(r"\.github/workflows/[\w-]+\.ya?ml", workflow["path"]), "workflow mismatch")
    ref = workflow["ref"]
    require(ref.startswith(("refs/tags/", "refs/heads/")), "unexpected build ref")
    dependencies = [d for d in definition["resolvedDependencies"]
                    if d["uri"] == f"git+{repo}@{ref}"]
    require(len(dependencies) == 1 and dependencies[0]["digest"]["gitCommit"] == doc["commitSha"],
            "source revision mismatch")
    run = doc["buildRunId"]
    invocation = predicate["runDetails"]["metadata"]["invocationId"]
    require(type(run) is int and run > 0 and re.fullmatch(
        re.escape(f"{repo}/actions/runs/{run}/attempts/") + r"[1-9]\d*", invocation), "run mismatch")


def validate(root, doc, scope, rules):
    name = doc["repository"]
    require(name in scope and scope[name] == doc["repositoryId"], "unadmitted repository")
    repo = f"https://github.com/styayur/{name}"
    sha = doc["commitSha"]
    review = doc["review"]
    require(re.fullmatch("[a-f0-9]{40}", sha) and doc["sourceUrl"] == f"{repo}/tree/{sha}"
            and review["commit"] == sha and review["name"] == name, "source identity mismatch")
    require(isinstance(doc["version"], str) and doc["version"].strip()
            and check(doc["license"]) not in rules["review"], "invalid version or license")
    findings = evaluate(review, rules)
    require(not findings, f"review failed {findings}")
    artifact = local(root, doc["artifact"])
    require(sha256(artifact) == doc["artifactSha256"], "artifact digest mismatch")
    notices(artifact, doc["notices"])
    check_sbom(sidecar(root, doc["sbom"]), doc, review["packages"])
    check_statement(sidecar(root, doc["provenance"]), doc, repo)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    args = parser.parse_args()
    doc = load(args.manifest)
    validate(args.manifest.parent, doc, load(POLICY / "observation-scope.json"),
             load(POLICY / "license-compatibility.json"))
    verify_source(doc["repository"], doc["commitSha"], doc["review"]["sourceSha256"])
    print(json.dumps({"consistency": "verified", "issuer": "requires independent verification"}))
