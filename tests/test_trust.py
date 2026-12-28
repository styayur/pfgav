import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from trust import RELEASE, decide, fingerprint, graph_index, instant, migrate, plan
from trust_watch import delta, snapshot

NOW = instant("2026-12-28T00:00:00Z")
END = "2026-12-29T00:00:00Z"
START = "2026-12-27T23:30:00Z"
ROW = dict(verifiedDigest="a"*64, commit="a"*40, name="test.zip", hold=False,
           checksums=[], publisher="NOT_FOUND", tag="v1", size=5, release=2)


def test_trust_revocation():
    item = migrate("3", ROW, 1)
    def check(facts, now=NOW):
        return decide(item, facts, now, active=True, new_release=True)
    facts = [dict(rule=k, result="VERIFIED", subject=fingerprint(item), source="test",
                  verifier="fixture.1", collected=START, expires=END) for k in RELEASE]
    assert check([])["status"] == "UNKNOWN"
    assert check(facts)["tier"] == "TRUSTED_RELEASE"
    assert check(facts[:-1])["tier"] == "LEGACY"
    assert check(facts, instant(END))["status"] == "STALE"
    assert check(facts+[dict(facts[0], result="REVOKED")])["status"] == "BLOCKED"
    item["commit"] = "b"*40
    assert check(facts)["failures"] == ["binding"]
    with pytest.raises(ValueError):
        migrate("3", dict(ROW, checksums=[["4", "b"*64, True]]), 1)


def test_graph():
    node = dict(id="a", version=1, type="Artifact", links=[], visibility="PUBLIC")
    for override in (dict(visibility="PRIVATE"), dict(links=["b"]), dict(version=2)):
        with pytest.raises(ValueError):
            graph_index([dict(node, **override)])
    assert graph_index([node, dict(node, id="b", links=["a"])])[1]["a"] == {"b"}


def test_incremental_matches_full():
    old = dict(lock=dict(expires=END, sha=1), build=dict(inputs=["lock"], expires=END),
               site=dict(inputs=["build"], expires=END), other=dict(expires=END))
    assert not plan(old, old, NOW)
    new = dict(old, lock=dict(expires=END, sha=2))
    assert plan(old, new, NOW) == {"lock": ["sha"], "build": ["upstream"], "site": ["upstream"]}
    assert plan(old, new, NOW, True).keys() == old.keys()
    assert plan(old, old, instant(END)).keys() == old.keys()
    del new["lock"]
    assert "missing input" in plan(old, new, NOW)["build"]


def test_release_history():
    asset = dict(id=2, digest="sha256:"+"1"*64, name="a", size=7, updated_at=END, browser_download_url="url")
    release = dict(id=1, draft=False, tag_name="v1", prerelease=False, published_at=START, assets=[asset])
    tags = {"v1": "a"*40}
    before = snapshot([release], tags)
    assert delta(before, snapshot([release], {"v1": "b"*40}))["changed"] == ["a2", "r1"]
    assert delta(before, snapshot([dict(release, assets=[])], tags))["removed"] == ["a2"]
    with pytest.raises(ValueError):
        snapshot([release, release], tags)
    with pytest.raises(ValueError):
        snapshot([release], {})


def test_cancelled_is_not_success():
    from automation_health import classify
    row = classify(dict(id=1, state="active", name="build", path="build.yml"),
                   [dict(workflow_id=1, created_at=START, head_sha="a", event="push",
                         conclusion="cancelled")], "a", dict(push=True), NOW)
    assert row["status"] == "FAILED" and row["head_failed"]
