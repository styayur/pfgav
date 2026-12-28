# SPDX-License-Identifier: AGPL-3.0-only

import json
from html.parser import HTMLParser
from urllib.parse import urlsplit

import pytest
import yaml

from scripts.build_site import COMMAND, FRONT_MATTER, LINKS, PAGES_SHA, REPOSITORY, ROOT, build


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.tags = []
        self.text = ""
        self.feed(path.read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))

    def handle_data(self, data):
        self.text += data

    def find(self, name):
        return [attrs for tag, attrs in self.tags if tag == name]


def test_static_bilingual_navigation(tmp_path):
    sha = "b" * 40
    build(tmp_path, sha)
    spec = json.loads((ROOT / "pfgav/specification.json").read_text(encoding="utf-8"))
    assert set(LINKS) == {section["id"] for section in spec["sections"]}
    assert len(list(tmp_path.rglob("*.html"))) == 14
    for lang, tree in (("en", tmp_path), ("zh", tmp_path / "zh")):
        for section in [None, *spec["sections"]]:
            here = tree / section["id"] if section else tree
            page = Page(here / "index.html")
            assert len(page.find("h1")) == 1
            assert page.find("html") == [{"lang": "en" if lang == "en" else "zh-CN"}]
            assert {"name": "source-revision", "content": sha} in page.find("meta")
            assert "CC BY-SA 4.0" in page.text and "AGPL-3.0-only" in page.text
            if section:
                assert [a["id"] for a in page.find("article")] == [r["id"] for r in section["rules"]]
                for rule in section["rules"]:
                    for field in ("text", "scope", "verify", "exception"):
                        assert rule[field][lang] in page.text
            else:
                assert COMMAND in page.text
                assert {link["href"] for link in page.find("a")} >= {key + "/" for key in LINKS}
            for tag, attrs in page.tags:
                target = attrs.get("href") or attrs.get("src")
                if not target:
                    continue
                if target.startswith("#"):
                    assert any(a.get("id") == target[1:] for _, a in page.tags)
                elif urlsplit(target).scheme:
                    assert tag == "a" and (target == REPOSITORY or target.startswith(f"{REPOSITORY}/blob/{sha}/"))
                else:
                    path = (here / target).resolve()
                    assert path.is_relative_to(tmp_path)
                    assert (path / "index.html" if target.endswith("/") else path).is_file()


def test_native_pages_match_static_preview_and_exclude_archives(tmp_path):
    sha = "a" * 40
    preview, docs = tmp_path / "preview", tmp_path / "docs"
    build(preview, sha)
    for extra in ["old/report.json", "private.md", "zh/other.txt"]:
        (docs / extra).parent.mkdir(parents=True, exist_ok=True)
        (docs / extra).write_text("unrelated")
    build(docs)
    build(docs, check=True)
    config = yaml.safe_load((docs / "_config.yml").read_text())
    assert config["exclude"] == ["old", "private.md", "zh/other.txt"]
    for path in preview.rglob("index.html"):
        source = (docs / path.relative_to(preview)).read_text(encoding="utf-8")
        assert source.startswith(FRONT_MATTER)
        assert source.removeprefix(FRONT_MATTER).replace(PAGES_SHA, sha) == path.read_text(encoding="utf-8")
    stale = docs / "index.html"
    stale.write_text("outdated")
    with pytest.raises(SystemExit, match="index.html"):
        build(docs, check=True)
    assert stale.read_text() == "outdated"


def test_tracked_pages_are_current():
    build(ROOT / "docs", check=True)
