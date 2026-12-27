from datetime import date
import json
import sys
from pathlib import Path
from zipfile import ZipFile
import hashlib

import jsonschema
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from license_scan import check, manifest
from license_audit import POLICY, drift, fingerprints, flags, load
from license_release import inspect
from license_registry import build, read, EVIDENCE
from license_issues import reconcile

RULES = load(POLICY / "license-compatibility.json")


def test_schemas_and_reproduction():
    for name in ("policy", "inventory", "exemptions", "compatibility"):
        schema = load(POLICY / f"license-{name}.schema.json")
        jsonschema.Draft202012Validator.check_schema(schema)
        jsonschema.validate(load(POLICY / f"license-{name}.json"), schema)
    for item in load(POLICY / "license-exemptions.json")["exemptions"]:
        assert date.fromisoformat(item["expires"]) > date.today()
    inventory = build()
    assert inventory == load(POLICY / "license-inventory.json")
    for r in inventory["repositories"]:
        assert r["visibility"] == "PUBLIC"
        record = read(EVIDENCE / (r["name"] + ".json.gz"))
        source = record.get("reviewedInputs", record["source"])
        assert not drift(r, r, source)
        if r["fork"] or r["mirror"]:
            assert r["decision"] == "UPSTREAM_PRESERVE"


def test_expression_and_upstream():
    assert check("(MIT OR Apache-2.0) AND BSD-3-Clause") == "(MIT OR Apache-2.0) AND BSD-3-Clause"
    assert check("GPL-3.0") == "AMBIGUOUS"
    assert check("AGPL-3.0-or-later") == "AGPL-3.0-or-later"
    assert check("MIT OR unknown") == "INVALID"
    assert check("LicenseRef-Unreviewed") == "CUSTOM"
    assert check(None) == "UNKNOWN"
    assert check("GPL-2.0-only WITH Classpath-exception-2.0").startswith("GPL-2.0-only WITH")


def test_mutations():
    current = read(EVIDENCE / "three-mesh-bvh.json.gz")["source"]
    prior = dict(fingerprints=fingerprints(current), boundaries=dict(current["notices"]))
    assert drift({}, prior, current) == []
    assert drift({}, None, current) == ["ADMISSION_REQUIRED"]
    current["notices"].clear()
    assert "BOUNDARY_CHANGED" in drift({}, prior, current)
    assert "ROOT_UNVERIFIED" in flags(current, RULES)
    manifest("package-lock.json", "package-lock.json",
             json.dumps({"packages": {"node_modules/fixture": {"version": "1.2.3"}}}), current)
    assert "DEPENDENCIES_CHANGED" in drift({}, prior, current)
    assert "DEPENDENCY_UNKNOWN" in flags(current, RULES)
    current["dependencies"][-1][3] = "GPL-2.0-only"
    assert "DISTRIBUTION_REVIEW" in flags(current, RULES)
    current["manifests"].update({"package.json": "MIT", "package-lock.json": "GPL-3.0-only"})
    assert "LOCK_MISMATCH" in flags(current, RULES)


def test_archive(tmp_path):
    file = tmp_path / "bundle.zip"
    with ZipFile(file, "w") as z:
        z.writestr("LICENSE", "fixture")
        z.writestr("NOTICE", "fixture")
    digest = "sha256:" + hashlib.sha256(file.read_bytes()).hexdigest()
    assert inspect(file, digest)["notices"] == 1
    with pytest.raises(ValueError):
        inspect(file, "sha256:bad")


def test_dedup_closure():
    assert reconcile([], True) == "create"
    assert reconcile(["open"], True) is None
    assert reconcile(["open"], False) == "close"
    assert reconcile(["closed"], True) == "reopen"
    assert reconcile(["open"], None) is None
    with pytest.raises(ValueError):
        reconcile(["closed", "open"], True)


def test_release_requires_versioned_distribution_and_source():
    from license_gate import evaluate
    record = dict(commit="a" * 40, builtFrom="a" * 40, noticesVerified=True, copyrightVerified=True,
                  inventoryComplete=True, distributionReviewed=True, sourceVerified=True,
                  networkService=True, deployedCommit="a" * 40, sourceLinkVerified=True,
                  packages=[dict(name="fixture", version="1.0", selectedLicense="MIT",
                                 compatible=True, use="bundled", evidence="LICENSE")])
    assert evaluate(record, RULES) == []
    record["deployedCommit"] = "b" * 40
    record["packages"][0]["selectedLicense"] = "NOASSERTION"
    assert evaluate(record, RULES) == ["NETWORK_SOURCE", "UNKNOWN_COMPONENT"]
