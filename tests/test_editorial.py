# SPDX-License-Identifier: AGPL-3.0-only
import json
import subprocess

import pytest

from pfgav import cli, core, editorial, github
from test_pfgav_core import transport


def test_redacted_rules_and_protected_content():
    sample = "gh" + "p_" + "a" * 36
    docs = {"README.md": "Current version: 2.0\n[help](guide.md#gone)\n[x](absent)\n"
            "本轮施工\nWorld-class tool\nexampletool\n/home/example/private\n" + sample,
            "guide.md": "# Here\n", "README.zh-CN.md": "当前版本：1.0",
            "vendor/old.md": "本轮施工\n[broken](absent)\n" + sample}
    rows = editorial.inspect(7, docs, set(docs), {"version": "1.0", "brands": ["ExampleTool"]})
    assert {r["rule"] for r in rows} == {"version", "anchor", "link", "handoff", "style",
                                       "brand", "local-path", "sensitive", "bilingual"}
    assert sum(r["rule"] == "sensitive" for r in rows) == 2
    assert sum(r["rule"] == "link" for r in rows) == 1
    assert all(s not in json.dumps(rows) for s in [sample, "example", "README", "absent"])


def test_snapshot_cli_and_reuse(tmp_path, capsys):
    repo = tmp_path / "repo1"
    repo.mkdir()

    def git(*args):
        return subprocess.check_output(["git", "-C", str(repo), *args], text=True).strip()

    git("init", "-q")
    readme = repo / "README.md"
    readme.write_text("# Hello\n[here](#hello)\n本轮施工\n", encoding="utf8")
    git("add", "README.md")
    git("-c", "user.name=Test", "-c", "user.email=test@example.org",
        "-c", "commit.gpgsign=false", "commit", "-qm", "example")
    sha = git("rev-parse", "HEAD")
    readme.write_text("[wrong](missing)", encoding="utf8")

    def source(path, tag):
        response, etag = transport(path, tag)
        if "/branches/" in path:
            response["commit"]["sha"] = sha
        return response, etag

    snapshot = core.audit(github.GitHub(6, source), "Ada")
    entry = tmp_path / "audit.json"
    entry.write_text(json.dumps(snapshot))
    output = tmp_path / "first.json"
    args = ["editorial", str(entry), str(tmp_path), "--output", str(output), "--json"]
    assert cli.main(args) == 0
    prior = core.read_json(output)
    assert json.loads(capsys.readouterr().out) == prior
    assert prior["review"] == 1 and prior["new_errors"] == 0
    assert cli.main(args) == 2
    issue = prior["projects"][0]["findings"][0]
    assert issue["rule"] == "handoff"
    exception = dict(id=issue["id"], reason="Historical example", until="2099-01-01")
    policy = {"exceptions": [exception]}
    run = editorial.review(snapshot, tmp_path, policy, prior)
    assert run["review"] == 0 and run["projects"][0]["reused"]
    exception["until"] = "2000-01-01"
    assert editorial.review(snapshot, tmp_path, policy, run)["review"] == 1
    prior["status"] = "INVALID"
    with pytest.raises(ValueError):
        editorial.review(snapshot, tmp_path, {}, prior)
    assert editorial.review(snapshot, repo, {})["status"] == "PARTIAL"


def test_errors_and_baselines(tmp_path, monkeypatch):
    snapshot = core.audit(github.GitHub(6, transport), "Ada")
    content = {"README.md": "[x](missing.md)"}
    monkeypatch.setattr(editorial, "_documents", lambda *args: (content, set(content), 0))
    first = editorial.review(snapshot, tmp_path, {})
    assert first["status"] == "BLOCKED"
    issue = first["projects"][0]["findings"][0]
    policy = {"exceptions": [dict(id=issue["id"], reason="old", until="2099-01-01")]}
    run = editorial.review(snapshot, tmp_path, policy, first)
    assert run["review"] == 1 and run["new_errors"] == 0
    assert not run["projects"][0]["findings"][0]["excepted"]
    with pytest.raises(ValueError):
        editorial.review(snapshot, tmp_path, {"projects": {"8": {}}})
    content["README.md"] = "```\n[code](absent)\n```\n[guide](guide.md#hello)"
    content["guide.md"] = "# Hello\n"
    assert not editorial.inspect(1, content, set(content), {})


def test_incomplete_identity_inventory_keeps_missing_count(tmp_path):
    snapshot = core.audit(github.GitHub(6, transport), "Ada")
    snapshot["repositories"] = []
    snapshot["coverage"].update(complete=False, total=3)
    report = editorial.review(snapshot, tmp_path, {})
    assert report["status"] == "PARTIAL"
    assert report["coverage"] == dict(total=3, incomplete=3, scope_complete=False)
