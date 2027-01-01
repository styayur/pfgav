# SPDX-License-Identifier: AGPL-3.0-only
import json
import subprocess

import pytest

from pfgav import editorial, editorial_queue


@pytest.fixture
def project(tmp_path):
    def git(folder, *args, data=None):
        return subprocess.check_output(
            ["git", "-C", str(tmp_path / folder), "-c", "user.name=Test",
             "-c", "user.email=test@example.org", "-c", "commit.gpgsign=false", *args],
            input=data, text=True).strip()

    for folder in ("repo", "lib"):
        (tmp_path / folder).mkdir()
        git(folder, "init", "-q")
        for name in ("a.md", "b.md"):
            (tmp_path / folder / name).write_text("Guide", encoding="utf-8")
        git(folder, "add", ".")
        git(folder, "commit", "-qm", "docs: start")
    pin = git("lib", "rev-parse", "HEAD")
    git("repo", "update-index", "--add", "--cacheinfo", "160000", pin, "module")
    link = git("repo", "hash-object", "-w", "--stdin", data="module/a.md")
    git("repo", "update-index", "--add", "--cacheinfo", "120000", link, "link.md")
    git("repo", "commit", "-qm", "build: pin module")
    row = dict(id=9, name="repo", sha=git("repo", "rev-parse", "HEAD"))
    snapshot = dict(owner="test", repositories=[row], digest="a"*64, coverage=dict(total=1, complete=True))
    plan = dict(shards=4, projects={"9": dict(modules=dict(module=dict(name="lib", sha=pin)),
                                             releases=[dict(id=32, tag="v1", body="Private draft")])})
    return snapshot, plan, git


def test_pinned_link_and_baseline(tmp_path, project):
    snapshot, plan, git = project
    (tmp_path / "lib/a.md").write_text("[broken](no)")
    git("lib", "commit", "-am", "docs: move ahead")
    prior = editorial.review(snapshot, tmp_path, {}, reviews=plan)
    assert prior["status"] == "PASS"
    assert prior["projects"][0]["reads"]["pinned-modules"] == 1
    assert editorial.review(snapshot, tmp_path, {}, prior)["status"] == "PARTIAL"
    plan["projects"]["9"]["modules"]["module"]["sha"] = git("lib", "rev-parse", "HEAD")
    assert editorial.review(snapshot, tmp_path, {}, prior, reviews=plan)["status"] == "PARTIAL"


@pytest.mark.parametrize("name", ["..", "/tmp", "../lib", "missing"])
def test_no_ambient_module_resolution(tmp_path, project, name):
    snapshot, plan, _ = project
    plan["projects"]["9"]["modules"]["module"]["name"] = name
    assert editorial.review(snapshot, tmp_path, {}, reviews=plan)["status"] == "PARTIAL"


def test_receipts_are_contextual(tmp_path, project):
    snapshot, plan, git = project
    first = editorial.review(snapshot, tmp_path, {}, reviews=plan)
    entries = first["projects"][0]["reading"]
    assert first["reading"]["pending"] == {"document": 3, "release": 1}
    assert first["reading"]["distinct_contents"] == 2
    assert len(set(entry["key"] for entry in entries)) == 4
    assert all(0 <= entry["shard"] < 4 for entry in entries)
    receipt = dict.fromkeys(editorial_queue.FIELDS, "private notes")
    receipt["decision"] = "KEEP"
    plan["receipts"] = {entry["key"]: receipt for entry in entries}
    second = editorial.review(snapshot, tmp_path, {}, first, reviews=plan)
    assert second["reading"]["reviewed"] == 4
    assert all(secret not in json.dumps(second) for secret in ("a.md", "Private draft", "private notes"))
    plan["projects"]["9"]["releases"][0]["body"] += " updated"
    assert editorial.review(snapshot, tmp_path, {}, reviews=plan)["reading"]["pending"] == {"release": 1}
    (tmp_path / "repo/a.md").write_text("Revised")
    git("repo", "commit", "-am", "docs: revise")
    snapshot["repositories"][0]["sha"] = git("repo", "rev-parse", "HEAD")
    result = editorial.review(snapshot, tmp_path, {}, reviews=plan)
    assert result["reading"]["reviewed"] == 0
    assert len(result["reading"]["unmatched"]) == 4
    del receipt["facts"]
    with pytest.raises(ValueError):
        editorial.review(snapshot, tmp_path, {}, reviews=plan)


@pytest.mark.parametrize("plan", [{"shards": True}, {"shards": 0}, {"projects": {"8": {}}},
                                  {"projects": {"9": {"releases": [{"id": 1}]}}}])
def test_invalid_plans(plan):
    with pytest.raises(ValueError):
        editorial_queue.load(plan, {9})


def test_bilingual_navigation_and_real_difference():
    body = "[Stable](https://github.com/owner/repo/releases/latest)"
    docs = {"README.md": body, "README.zh-CN.md": body,
            "README_EN.md": "# Name\n[English](README.md) · [中文](README.zh-CN.md)"}
    assert not editorial.inspect(9, docs, set(docs), {"bilingual": True})
    docs["README.zh-CN.md"] = "当前版本：2.0"
    assert [r["rule"] for r in editorial.inspect(9, docs, set(docs), {})] == ["bilingual"]
