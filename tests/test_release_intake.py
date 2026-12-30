import hashlib
from pathlib import Path
import sys
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from release_intake import intake
from trust_watch import pages


def test_delta_only():
    asset = dict(id=2, name="file", size=1, digest="sha256:" + hashlib.sha256(b"a").hexdigest(),
                 browser_download_url="https://github.com/styayur/test/releases/download/v1/file")
    releases = [dict(id=3, tag_name="v1", assets=[asset])]
    args = ("test", 1, releases, {"v1": "0"*40})
    change = dict(added=["a2"], changed=[])
    assert intake(*args, dict(added=[], changed=[]), None) == {}

    def save(url, path, size):
        path.write_bytes(b"a")
    assert intake(*args, change, save)["a2"]["decision"]["tier"] == "LEGACY"
    assert intake(*args, dict(added=[], changed=["a2"]), save)["a2"]["decision"]["status"] == "BLOCKED"
    with pytest.raises(ValueError):
        intake(*args, change, lambda url, path, size: path.write_bytes(b"b"))
    asset["browser_download_url"] = "https://example.org/"
    with pytest.raises(ValueError):
        intake(*args, change, save)


def test_faults():
    from subprocess import CompletedProcess, TimeoutExpired
    with patch("trust_watch.subprocess.run") as api, patch("trust_watch.time.sleep") as sleep:
        api.side_effect = [TimeoutExpired("gh", 90), CompletedProcess([], 1, b"", b"HTTP 403 rate limit"),
                           CompletedProcess([], 0, b"[[1]]")]
        assert pages("public") == [1]
        assert sleep.call_count == 2
        api.side_effect = None
        api.return_value = CompletedProcess([], 1, b"", b"HTTP 403")
        with pytest.raises(PermissionError):
            pages("public")
        api.return_value = CompletedProcess([], 0, b"[[1],[2]]")
        with pytest.raises(ValueError):
            pages("public")


def test_reviewed_download_batches(monkeypatch):
    from trust import fingerprint
    import trust_watch as watch

    tags = {"v1": "a" * 40}
    assets = [dict(id=i, name=f"{i}.zip", size=300 * 1024**2, digest="sha256:" + str(i) * 64,
                   updated_at="2026-12-30T00:00:00Z", browser_download_url=f"https://example.org/{i}",
                   uploader=dict(id=7)) for i in (1, 2)]
    release = dict(id=5, tag_name="v1", draft=False, prerelease=False, author=dict(id=7),
                   published_at="2026-12-30T00:00:00Z", assets=assets)
    current = watch.snapshot([release], tags)
    change = watch.delta({}, current)
    with pytest.raises(ValueError, match="budget"):
        intake("app", 9, [release], tags, change, None)
    monkeypatch.setattr(watch, "REVIEWED_INTAKE", {9: ("app", 5, 7, "a1", fingerprint(current))})
    with pytest.raises(ValueError, match="budget"):
        watch.reviewed_intake("app", 10, [release], tags, change)

    def fetch(name, rid, releases, refs, changes):
        return {k: k for k in changes["added"] if k.startswith("a")}

    with patch("trust_watch.intake", side_effect=fetch) as verifier:
        got = watch.reviewed_intake("app", 9, [release], tags, change)
        assert got == {"a1": "a1", "a2": "a2"}
        assert [c.args[-1]["added"] for c in verifier.call_args_list if c.args[-1]["added"]] == [["a1"], ["a2"]]
    with pytest.raises(ValueError, match="reviewed release"):
        watch.reviewed_intake("other", 9, [release], tags, change)
    for field, value in [("id", 3), ("digest", "sha256:" + "f" * 64),
                         ("name", "new.zip"), ("updated_at", "2026-12-31T00:00:00Z"),
                         ("browser_download_url", "https://example.org/new")]:
        replaced = dict(release, assets=[assets[0], dict(assets[1], **{field: value})])
        with pytest.raises(ValueError, match="identity"):
            watch.reviewed_intake("app", 9, [replaced], tags, change)
    # Crowding the second reviewed batch must fail before a real download.
    crowded = dict(release, assets=assets + [dict(assets[1], id=3)])
    identities = watch.snapshot([crowded], tags)
    with monkeypatch.context() as scoped:
        scoped.setattr(watch, "REVIEWED_INTAKE", {9: ("app", 5, 7, "a1", fingerprint(identities))})
        def first_only(name, rid, releases, refs, changes):
            if changes["added"] == ["a1"]:
                return {"a1": {}}
            return intake(name, rid, releases, refs, changes, None)

        with patch("trust_watch.intake", side_effect=first_only):
            with pytest.raises(ValueError, match="budget"):
                watch.reviewed_intake("app", 9, [crowded], tags, watch.delta({}, identities))
    for bad in ([], [dict(release, author=dict(id=8))], [dict(release, assets=assets[:1])],
                [dict(release, assets=[assets[0], dict(assets[1], uploader=dict(id=8))])],
                [dict(release, assets=[assets[0], dict(assets[1], size=1)])]):
        with pytest.raises(ValueError, match="reviewed release"):
            watch.reviewed_intake("app", 9, bad, tags, change)
    with pytest.raises(ValueError, match="identity"):
        watch.reviewed_intake("app", 9, [release], {"v1": "b" * 40}, change)
    with pytest.raises(ValueError, match="incomplete"):
        watch.reviewed_intake("app", 9, [release], tags, dict(change, added=["r5", "a1"]))
    with patch("trust_watch.intake", return_value={}):
        with pytest.raises(ValueError, match="incomplete"):
            watch.reviewed_intake("app", 9, [release], tags, change)
    extra = dict(release, id=6, tag_name="v2", assets=[dict(a, id=a["id"] + 2) for a in assets])
    more = dict(change, added=change["added"] + ["r6", "a3", "a4"])
    with pytest.raises(ValueError, match="budget"):
        watch.reviewed_intake("app", 9, [release, extra], tags, more)
