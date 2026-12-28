"""Synthetic evidence for the offline consistency check, never publication data."""
from datetime import date
import hashlib
import json
from pathlib import Path
import sys
import zipfile

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from distribution_gate import validate, sha256
from license_audit import load, POLICY, check_exemptions


def bundle(tmp_path):
    sha = "f" * 40
    name = "example"
    url = "https://github.com/styayur/example"
    ref = "refs/tags/v1"
    workflow = ".github/workflows/build.yml"
    binary = tmp_path / "example.zip"
    with zipfile.ZipFile(binary, "w") as archive:
        archive.writestr("LICENSE", b"review fixture")
    digest = sha256(binary)
    review = dict(name=name, commit=sha, builtFrom=sha, noticesVerified=True, copyrightVerified=True,
                  inventoryComplete=True, distributionReviewed=True, sourceVerified=True,
                  networkService=True, deployedCommit=sha, sourceLinkVerified=True,
                  packages=[dict(name="library", version="1", selectedLicense="MIT AND Apache-2.0",
                                 compatible=True, use="bundled", evidence="LICENSE")])
    sbom = dict(bomFormat="CycloneDX", specVersion="1.6", components=[dict(name="library", version="1")],
                metadata=dict(component=dict(name=binary.name, version="1",
                                             hashes=[dict(alg="SHA-256", content=digest)])))
    statement = dict(_type="https://in-toto.io/Statement/v1", predicateType="https://slsa.dev/provenance/v1",
                     subject=[dict(name=binary.name, digest=dict(sha256=digest))],
                     predicate=dict(buildDefinition=dict(
                         externalParameters=dict(workflow=dict(repository=url, ref=ref, path=workflow)),
                         resolvedDependencies=[dict(uri=f"git+{url}@{ref}", digest=dict(gitCommit=sha))]),
                         runDetails=dict(metadata=dict(invocationId=url + "/actions/runs/5/attempts/1"))))
    doc = dict(repository=name, repositoryId=8, version="1", license="MIT", commitSha=sha,
               sourceUrl=f"{url}/tree/{sha}", buildWorkflow=workflow, buildRunId=5, review=review,
               artifact=binary.name, artifactSha256=digest,
               notices=[dict(path="LICENSE", sha256=hashlib.sha256(b"review fixture").hexdigest())])
    for key, data in (("sbom", sbom), ("provenance", statement)):
        path = tmp_path / (key + ".json")
        path.write_text(json.dumps(data), encoding="utf8")
        doc[key] = dict(file=path.name, sha256=sha256(path))
    return doc


def verify(tmp_path, doc):
    validate(tmp_path, doc, {"example": 8}, load(POLICY / "license-compatibility.json"))


@pytest.mark.parametrize("field,bad", [
    ("repositoryId", 9), ("repository", "other"), ("version", "2"),
    ("artifact", "../example.zip"), ("artifactSha256", "0" * 64),
    ("buildRunId", 55), ("buildWorkflow", ".github/workflows/other.yml"),
    ("sourceUrl", "https://github.com/styayur/example/tree/main"), ("license", "not-a-license"),
    ("notices", []), ("notices", [dict(path="LICENSE", sha256="0" * 64)])])
def test_reject_drift(tmp_path, field, bad):
    doc = bundle(tmp_path)
    verify(tmp_path, doc)
    doc[field] = bad
    with pytest.raises(ValueError):
        verify(tmp_path, doc)


@pytest.mark.parametrize("side", ["sbom", "provenance"])
def test_reject_rehashed_unrelated_evidence(tmp_path, side):
    doc = bundle(tmp_path)
    path = tmp_path / doc[side]["file"]
    data = load(path)
    if side == "sbom":
        data["components"][0]["version"] = "2"
    else:
        data["predicate"]["buildDefinition"]["resolvedDependencies"][0]["digest"]["gitCommit"] = "e" * 40
    path.write_text(json.dumps(data), encoding="utf8")
    with pytest.raises(ValueError, match="digest mismatch"):
        verify(tmp_path, doc)
    doc[side]["sha256"] = sha256(path)
    with pytest.raises(ValueError, match="component set|source revision"):
        verify(tmp_path, doc)


def test_expiry_is_exclusive():
    row = dict(repositoryId=8, scope="tool", owner="maintainer", reason="test", evidence="record",
               expires="2026-12-28")
    check_exemptions([row], {"example": 8}, date(2026, 12, 27))
    for scope, today in [({"example": 9}, date(2026, 12, 27)), ({"example": 8}, date(2026, 12, 28))]:
        with pytest.raises(ValueError):
            check_exemptions([row], scope, today)

