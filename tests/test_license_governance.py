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
from license_transition import reviewed, verify_review, verify_anchor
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
        source = reviewed(record)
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


@pytest.mark.parametrize("field", ["ownership", "source", "compatibility", "distribution", "limits"])
def test_increment_requires_review(field):
    root = EVIDENCE / "transitions/AnamaAura"
    original = read(EVIDENCE / "AnamaAura.json.gz")["source"]
    current = read(root / "0001.json.gz")["snapshot"]
    review = load(root / "0001.json")
    verify_review("AnamaAura", original, current, review)
    with pytest.raises(ValueError):
        verify_review("AnamaAura", original, current, dict(review, **{field: " "}))


def test_increment_rejects_replacement_and_mismatched_packages():
    root = EVIDENCE / "transitions/AnamaAura"
    original = read(EVIDENCE / "AnamaAura.json.gz")["source"]
    current = read(root / "0001.json.gz")["snapshot"]
    review = load(root / "0001.json")
    first, *rest = review["packages"]
    for packages in (rest, rest + [first, first], rest + [dict(first, compatible="false")],
                     rest + [dict(first, selected="Unknown")], rest + [dict(first, sha256="invalid")],
                     rest + [dict(first, source="file:///local")], rest + [dict(first, notices={})]):
        with pytest.raises(ValueError):
            verify_review("AnamaAura", original, current, dict(review, packages=packages))
    with pytest.raises(ValueError):
        verify_review("AnamaAura", current, current, review)
    with pytest.raises(ValueError):
        verify_review("AnamaAura", original, dict(current, notices={}), review)
    with pytest.raises(ValueError):
        verify_anchor({"AnamaAura": 1399679894})


def test_review_digest_is_checked_on_replay(tmp_path, monkeypatch):
    import license_transition
    root = EVIDENCE / "transitions/AnamaAura"
    target = tmp_path / "AnamaAura"
    target.mkdir()
    (target / "0001.json.gz").write_bytes((root / "0001.json.gz").read_bytes())
    review = load(root / "0001.json")
    review["packages"][0]["sha256"] = "0" * 64
    (target / "0001.json").write_text(json.dumps(review), encoding="utf8")
    monkeypatch.setattr(license_transition, "TRANSITIONS", tmp_path)
    with pytest.raises(ValueError, match="altered review"):
        reviewed(read(EVIDENCE / "AnamaAura.json.gz"))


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


def test_reviewed_scope_requires_exact_regular_files():
    from license_scan import verify_scope
    entry = {"path": "src/main.ts", "blob": "a" * 40}
    notice = dict(files=[entry], spdxExpression="AGPL-3.0-only OR MPL-2.0")
    text = json.dumps(notice)
    assert verify_scope(text, {"src/main.ts": "a" * 40}) == []
    assert verify_scope(text, {"src/main.ts": "b" * 40}) == ["src/main.ts"]
    assert verify_scope(text, {}) == ["src/main.ts"]
    assert verify_scope("{}", {}) == []
    notice["files"].append(entry)
    assert verify_scope(json.dumps(notice), {}) == ["INVALID_MANIFEST"]
    current = read(EVIDENCE / "fitimart.json.gz")["source"]
    prior = dict(fingerprints=fingerprints(current), boundaries=current["notices"])
    current["scopeErrors"] = ["src/main.ts"]
    assert "FILE_GRANT_REVIEW" in drift({}, prior, current)
    assert "FILE_GRANT_REVIEW" in flags(current, RULES)


def test_gate_rejects_unresolved_choice_and_string_attestations():
    from license_gate import evaluate
    record = dict(commit="a" * 40, builtFrom="a" * 40, noticesVerified="false", copyrightVerified=True,
                  distributionReviewed=True, inventoryComplete=True, sourceVerified=True,
                  networkService=False, packages=[])
    assert evaluate(record, RULES) == ["COVERAGE", "NOTICES"]
    record["noticesVerified"] = True
    for expr in ["MIT OR Apache-2.0", "MIT AND GPL-2.0-only"]:
        record["packages"] = [dict(name="fixture", version="1", use="linked", selectedLicense=expr,
                                   evidence="COPYING", compatible=True)]
        assert evaluate(record, RULES) == ["COMPATIBILITY"]


def test_npm_increment_binds_declarations_and_tarballs():
    import npm_transition
    root = EVIDENCE / "transitions/ripple"
    before = read(EVIDENCE / "ripple.json.gz")["source"]
    after = read(root / "0001.json.gz")["snapshot"]
    review = load(root / "0001.json")
    verify_review("ripple", before, after, review)
    first, *rest = review["packages"]
    assert len(review["change"]["added"]) == 8
    assert len(rest) == 8 and first["use"] == "cli"
    for override in (dict(use="browser"), dict(integrity="sha512-invalid"), dict(declared="MIT"),
                     dict(source="https://other.invalid/package"), dict(compatible=False), dict(notices={})):
        with pytest.raises(ValueError):
            verify_review("ripple", before, after, dict(review, packages=[dict(first, **override), *rest]))
    with pytest.raises(ValueError):
        verify_review("ripple", before, after, dict(review, packages=rest))
    with pytest.raises(ValueError):
        npm_transition.inspect_archive(b"unrelated", first)
    with pytest.raises(ValueError):
        npm_transition.additions(before, dict(after, notices=dict(after["notices"], LICENSE="0" * 40)))
    with pytest.raises(ValueError):
        npm_transition.additions(before, dict(after, declared=after["declared"][1:]))


def test_admitted_renames_preserve_evidence_and_reject_identity_changes():
    from license_transition import historical_scope
    live = load(POLICY / "observation-scope.json")
    evidence = historical_scope(live)
    assert evidence["whinset"] == live["cangeq"] == 1378504882
    assert evidence["publishing-workbench"] == live["suseng"] == 1409472340
    assert len(evidence) == len(live)
    for changed in ({"cangeq": 1}, {"whinset": 2}, {"extra": live["suseng"]}):
        with pytest.raises(ValueError):
            verify_anchor({**live, **changed})
