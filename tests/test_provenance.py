import hashlib
import json
from pathlib import Path
import sys
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from pages_info import stage
import release_watch as watch


def test_site_binding(tmp_path):
    index = tmp_path / "index.html"
    index.write_bytes(b"<body>OK</BODY>\r\n")
    stage(tmp_path, "styayur/demo", "b"*40, ["LICENSE", "THIRD-PARTY-NOTICES.md", "secret", "licensing.json"])
    page = (tmp_path / "source-info.html").read_text(encoding="utf8")
    result = json.loads((tmp_path / "source-info.json").read_bytes())
    assert result["indexSha256"] == hashlib.sha256(index.read_bytes()).hexdigest()
    assert f'/tree/{"b"*40}/LICENSE' in page
    assert "THIRD-PARTY-NOTICES.md" in page and "secret" not in page
    assert b"source-info.html" in index.read_bytes()
    with pytest.raises(ValueError):
        stage(tmp_path, "styayur/demo", "b"*40, [])


def test_site_disclosure_respects_csp(tmp_path):
    index = tmp_path / "index.html"
    header = b"""<meta http-equiv="Content-Security-Policy" content="default-src 'self'"><body>OK"""
    index.write_bytes(header + b"</body>")
    stage(tmp_path, "styayur/demo", "c"*40, ["LICENSE"])
    for path in (index, tmp_path / "source-info.html"):
        data = path.read_bytes()
        assert b'<link rel="stylesheet" href="./source-info.css">' in data
        assert b"style=" not in data and b"<style" not in data
    assert index.read_bytes().startswith(header)
    assert b'class="pfgav-source-link"' in index.read_bytes()
    assert b'a.pfgav-source-link{position:fixed' in (tmp_path / "source-info.css").read_bytes()


def test_disclosure_preserves_existing_stylesheet(tmp_path):
    index = tmp_path / "index.html"
    index.write_bytes(b"<body>OK</body>")
    styles = tmp_path / "source-info.css"
    styles.write_bytes(b"/* original */")
    with pytest.raises(ValueError, match="conflicting disclosure"):
        stage(tmp_path, "styayur/demo", "d"*40, [])
    assert styles.read_bytes() == b"/* original */"
    assert index.read_bytes() == b"<body>OK</body>"


@pytest.mark.parametrize("repo,sha", [("example/demo", "a"*40), ("styayur/demo", "main")])
def test_unsafe_site(tmp_path, repo, sha):
    with pytest.raises(ValueError):
        stage(tmp_path, repo, sha, [])


def test_unadmitted_sample(monkeypatch):
    monkeypatch.setattr(watch, "api", lambda url: dict(id=1, private=True))
    with pytest.raises(ValueError):
        watch.observe("demo", 1, 0)


@pytest.mark.parametrize("items,expected", [([], "MISSING"), ([{}], "PRESENT_UNVERIFIED")])
def test_observe_only(monkeypatch, items, expected):
    values = iter([dict(id=1, private=False, visibility="public", full_name="styayur/demo"),
                   [dict(id=2, draft=False, prerelease=False, published_at="now", tag_name="v1",
                         assets=[dict(name="app.zip", id=3, size=12, download_count=4,
                                      digest="sha256:"+"a"*64)])], dict(attestations=items)])
    monkeypatch.setattr(watch, "api", lambda url: next(values))
    monkeypatch.setattr(watch, "probe", lambda *args: {"app.zip": "UNVERIFIED"})
    result = watch.observe("demo", 1, 0)
    assert result["origin"] == expected and result["archive"] == "UNVERIFIED"
from archive_gate import bill, notices
from zipfile import ZipFile


@pytest.mark.parametrize("path", ["../notice", "/abs", "C:/note", "app\\exe", "a/../b"])
def test_bad_members(tmp_path, path):
    archive = tmp_path / "app"
    with ZipFile(archive, "w") as z:
        z.writestr(path.replace("\\", "|"), "s")
    # Windows normalizes separators when writing a ZipInfo. Exercise the raw bytes.
    if "\\" in path:
        archive.write_bytes(archive.read_bytes().replace(b"app|exe", b"app\\exe"))
    with pytest.raises(ValueError):
        bill(archive, hashlib.sha256(archive.read_bytes()).hexdigest(), "a.zip", "now")


def test_coverage_unknown(tmp_path):
    archive = tmp_path / "app"
    with ZipFile(archive, "w") as z:
        z.writestr("file", "s")
    data = bill(archive, hashlib.sha256(archive.read_bytes()).hexdigest(), "a.zip", "now")
    assert data["components"][0]["hashes"][0]["content"] == hashlib.sha256(b"s").hexdigest()
    assert data["metadata"]["component"]["properties"][0]["value"] == "UNKNOWN"
    with pytest.raises(ValueError):
        bill(archive, "wrong", "a.zip", "now")


def test_notice_hash():
    sha = hashlib.sha256(b"terms").hexdigest()
    rows = [dict(name="x", version="1", use="bundled", selectedLicense="MIT", noticeSha256=sha)]
    assert notices(rows, {sha: "terms"}).endswith(b"\nterms")
    with pytest.raises(ValueError):
        notices(rows, {sha: "edited"})


@pytest.mark.parametrize("prefix", ['"# ', '`// ', "'@echo off\\nrem "])
def test_embedded(prefix):
    from license_scan import expression, SPDX
    marker = "SPDX-License-" + "Identifier: "
    assert expression(SPDX.search(prefix + marker + r"MIT\ncode")) == "MIT"
    assert expression(SPDX.search(prefix + marker + r"bad\ncode")) == "bad"
    assert expression(SPDX.search("# " + marker + r"MIT\nbad")) == r"MIT\nbad"


def test_inline_license_quote_has_a_bounded_markdown_context():
    from license_scan import expression, SPDX, check
    marker = "SPDX-License-" + "Identifier: "
    line = "| Three.js | 文件头含 `" + marker + "MIT`） | https://threejs.org/ |"
    assert expression(SPDX.search(line), markdown=True) == "MIT"
    assert check(expression(SPDX.search(line))) == "INVALID"
    for line in (marker + "MIT` junk", "`" + marker + "MIT | unfinished"):
        assert check(expression(SPDX.search(line), markdown=True)) == "INVALID"
    bad = "`" + marker + "MIT AND unknown`"
    assert check(expression(SPDX.search(bad), markdown=True)) == "INVALID"


def test_components(monkeypatch):
    from license_audit import changed_components, POLICY, load
    import subprocess
    assert set(load(POLICY / "component-objects.json")) <= set(load(POLICY / "observation-scope.json"))
    monkeypatch.setattr(subprocess, "check_output", lambda *a, **kw: b"040000 tree abc\tvendor\0")
    assert not changed_components(".", "x", {"vendor": "abc"})
    assert changed_components(".", "x", {"vendor": "def"})
    assert changed_components(".", "x", {"vendor": "abc", "lost": "xyz"})


@pytest.mark.parametrize("change", [{}, {"run_attempt": 2}, {"head_sha": "c"*40},
                                    {"conclusion": "skipped"}, {"steps": []}, {"name": "unit"}])
def test_security_job(change):
    from archive_gate import security_job
    repo = {"full_name": "styayur/demo"}
    path = ".github/workflows/audit.yml"
    run = dict(id=1, head_repository=repo, repository=repo, path=path, event="push",
               head_sha="b"*40, run_attempt=1, conclusion="success")
    job = dict(id=2, name="safety", run_id=1, head_sha="b"*40, run_attempt=1,
               conclusion="success", steps=[dict(name="audit", conclusion="success")])
    job.update(change)
    record = dict(name="demo", commit="b"*40,
                  securityJob=dict(id=2, workflow=path, name="safety", step="audit"))
    responses = {"repos/styayur/demo/actions/jobs/2": job, "repos/styayur/demo/actions/runs/1": run}
    if change:
        with pytest.raises(ValueError):
            security_job(record, responses.__getitem__)
    else:
        assert security_job(record, responses.__getitem__)["attempt"] == 1
