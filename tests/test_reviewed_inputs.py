# SPDX-License-Identifier: AGPL-3.0-only
"""Exact incremental reviews must never admit another revision or a substituted package."""
import copy
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from license_audit import load
from license_registry import EVIDENCE, read
from license_transition import TRANSITIONS, delta, verify_review
import lock_review


@pytest.mark.parametrize("name,target", sorted(lock_review.REVIEWS))
def test_bounded_revision(name, target):
    original = read(EVIDENCE / (name + ".json.gz"))
    before = original.get("reviewedInputs", original["source"])
    path = TRANSITIONS / name
    for item in sorted(path.glob("*.json")):
        review = load(item)
        after = read(item.with_suffix(".json.gz"))["snapshot"]
        if after["head"] != target:
            before = after
            continue
        verify_review(name, before, after, review)
        with pytest.raises(ValueError):
            verify_review(name, dict(before, head="0" * 40), after, review)
        bad = copy.deepcopy(review)
        if bad["packages"]:
            bad["packages"][0]["notices"] = {}
        else:
            bad["packages"] = [{"name": "extra"}]
        with pytest.raises(ValueError):
            verify_review(name, before, after, bad)
        if "pnpm" in review:
            bad = copy.deepcopy(review)
            bad["pnpm"]["workspaceAfter"] = "0" * 40
            with pytest.raises(ValueError):
                verify_review(name, before, after, bad)
            with pytest.raises(ValueError):
                verify_review(name, before, after, dict(review, packages=review["packages"][:-1]))
        if name == "glyphibe":
            assert {p["lock"] for p in review["packages"]} == {
                "apps/desktop/package-lock.json", "apps/extension/package-lock.json"}
            with pytest.raises(ValueError):
                verify_review(name, before, after, dict(review, packages=[
                    p for p in review["packages"] if p["lock"] == "apps/desktop/package-lock.json"]))
        if name == "calligra":
            with pytest.raises(ValueError):
                verify_review(name, before, after, dict(review, runtime=[]))
        for changed in (dict(after, head="0" * 40), dict(after, readme={"unreviewed": []}),
                        dict(after, scopeErrors=["unapproved"])):
            with pytest.raises(ValueError):
                verify_review(name, before, changed, review)
        with pytest.raises(ValueError):
            delta(name, before, dict(after, head="0" * 40))
        break
    else:
        pytest.fail("missing exact input record")


def test_changed_release_url_cannot_mask_a_different_digest():
    from trust_watch import delta as compare, snapshot
    tag = "v1.0.0"
    asset = dict(id=1, name="artifact.zip", size=100, updated_at="2026-12-29T00:00:00Z",
                 browser_download_url="https://github.com/styayur/cangeq/releases/download/v1.0.0/artifact.zip",
                 digest="sha256:" + "a" * 64)
    release = dict(id=2, draft=False, tag_name=tag, published_at="2026-12-29T00:00:00Z",
                   prerelease=True, assets=[asset])
    tags = {tag: "a" * 40}
    original = snapshot([release], tags)
    for field, value in [("digest", "sha256:" + "b" * 64), ("size", 101),
                         ("browser_download_url", asset["browser_download_url"].replace("cangeq", "whinset"))]:
        changed = snapshot([dict(release, assets=[dict(asset, **{field: value})])], tags)
        assert compare(original, changed) == dict(added=[], removed=[], changed=["a1"])
    assert compare(original, snapshot([release], {tag: "b" * 40}))["changed"] == ["a1", "r2"]
