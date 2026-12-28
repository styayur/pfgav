"""Reconcile a frozen public review independently of live admission changes."""
from collections import Counter
import gzip
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "evidence/licensing/assurance"


def read(name):
    with gzip.open(ROOT / (name + ".json.gz"), "rt", encoding="utf8") as stream:
        return json.load(stream)


def test_public_snapshot_identity_and_denominators():
    result = json.loads((ROOT / "closure.json").read_bytes())
    scope = result["scope"]
    portfolio = read("portfolio")
    ids = {r["repository"]: r["id"] for r in portfolio}
    assert len(ids) == len(set(ids.values())) == len(portfolio) == scope["public"]
    for table in ("sites", "flags", "pulls", "ledger", "dependencies", "history", "artifacts"):
        for row in read(table):
            assert row["repository"] in ids
    flags = read("flags")
    assert len(flags) == scope["reviewRepositories"]
    assert sum(len(r["items"]) for r in flags) == scope["flags"]
    assert all(r["id"] == ids[r["repository"]] for r in flags)
    assert len({(r["repository"], r["index"]) for r in read("dependencies")}) == scope["dependencyRows"]
    pulls = read("pulls")
    assert sum(len(p.get("blobs", {})) for p in pulls) == scope["grants"]
    assert sum(len(p.get("blobs", {})) for p in pulls if p["merged"]) == scope["mergedGrants"]
    assert all(all(p.get("blobs", {}).values()) for p in pulls)
    assert len(read("sites")) == scope["sites"]
    if any(g["status"] != "PASSED" for g in result["gates"].values()):
        assert result["PORTFOLIO_LICENSING_ACCEPTANCE"] == "BLOCKED"


def test_release_identity_and_evidence_levels():
    closure = json.loads((ROOT / "closure.json").read_bytes())
    history = read("history")
    assert len(history) == closure["scope"]["releases"]
    expected = {i: (r["repository"], r["tag"], r["commit"]) for r in history for i in r["assets"]}
    assets = read("artifacts")
    assert len(expected) == len(assets) == closure["scope"]["attachments"]
    assert len(set(a["id"] for a in assets)) == len(assets)
    assert [a for a in assets if a["latest"]] == read("current")
    assert len(read("current")) == closure["scope"]["latestAttachments"]
    assert Counter(a["level"] for a in assets) == closure["levels"]
    proofs = read("proofs")
    sboms = read("sboms")
    for asset in assets:
        assert expected[asset["id"]] == (asset["repository"], asset["version"], asset["commitSha"])
        if asset["sbom"]:
            assert asset["sbom"]["ref"] in sboms
        if asset["level"] != "insufficient":
            assert asset["expected"] == "sha256:" + asset["artifactSha256"]
        if asset["level"] == "verified-origin":
            assert asset["builtFrom"] == asset["commitSha"]
            assert asset["buildRunId"] and asset["buildWorkflow"]
            receipt = proofs[asset["proofReceipt"]]
            assert receipt["verified"]
            assert any(
                s["name"] == asset["artifact"] and s["digest"]["sha256"] == asset["artifactSha256"]
                for entry in receipt["receipt"]
                for s in entry["verificationResult"]["statement"]["subject"]
            )
