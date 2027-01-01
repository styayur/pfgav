# SPDX-License-Identifier: AGPL-3.0-only
"""Build both language trees directly from the packaged PFGAV specification."""

import argparse
import json
import os
import posixpath
import re
import subprocess
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = "https://github.com/styayur/pfgav"
COMMAND = f"uvx --from git+{REPOSITORY}.git@main pfgav init"
PAGES_SHA = "{{ site.github.build_revision }}"
FRONT_MATTER = "---\nlayout: null\n---\n"
LANGUAGES = {"en": "en", "zh": "zh-CN"}
LINKS = {
    "principles": ("Principles", "原则"),
    "specification": ("Specification", "规范"),
    "architecture": ("Architecture", "架构"),
    "quickstart": ("Quickstart", "快速开始"),
    "measurement": ("Measurement", "度量"),
    "experience": ("Experience", "经验库"),
}


def revision():
    sha = os.environ.get("GITHUB_SHA") or subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
    ).strip()
    if not re.fullmatch("[0-9a-f]{40}", sha):
        raise ValueError("Expected a full Git revision")
    return sha


def route(language, slug=""):
    return posixpath.join("zh" if language == "zh" else ".", slug)


def command(zh):
    hint = ("需要安装 uv 和 Git。命令从主分支运行 CLI，在本地生成接入计划和配置。"
            if zh else "Requires uv and Git. Runs the CLI from main to prepare a local plan and configuration.")
    return f"""
    <div class="command">
      <code id="command">{escape(COMMAND)}</code>
      <button hidden data-copy="{'复制' if zh else 'Copy'}" data-copied="{'已复制' if zh else 'Copied'}"
        data-manual="{'请手动复制' if zh else 'Copy manually'}" aria-live="polite"></button>
    </div>
    <details class="hint"><summary><i aria-hidden="true">i</i>{'运行环境' if zh else 'Before you run'}</summary>
      <p>{hint}</p>
    </details>"""


def rule(item, lang):
    labels = ("适用范围", "验证", "例外") if lang == "zh" else ("Scope", "Verification", "Exceptions")
    fields = "".join(
        f"<dt>{label}</dt><dd>{escape(item[key][lang])}</dd>"
        for label, key in zip(labels, ("scope", "verify", "exception"))
    )
    identifier = escape(item["id"])
    return f"""
    <article id="{identifier}">
      <h2><a href="#{identifier}"><code>{identifier}</code> {escape(item['title'][lang])}</a></h2>
      <p>{escape(item['text'][lang])}</p>
      <details>
        <summary>{'适用范围与验证方式' if lang == 'zh' else 'Scope and verification'}</summary>
        <dl>{fields}</dl>
      </details>
    </article>"""


def render(spec, lang, section, sha):
    zh = lang == "zh"
    slug = section["id"] if section else ""
    here = route(lang, slug)
    root = posixpath.relpath(".", here)
    home = posixpath.relpath(route(lang), here) + "/"
    label = escape(section["title"][lang]) if section else "pfgav."
    heading = f"{label} · PFGAV" if section else "PFGAV · Portfolio Framework for Governance, Assurance &amp; Verification"
    links = []
    for item in spec["sections"]:
        target = posixpath.relpath(route(lang, item["id"]), here) + "/"
        active = ' aria-current="page"' if item["id"] == slug else ""
        links.append(f'<a href="{target}"{active}>{LINKS[item["id"]][zh]}</a>')
    languages = []
    for key, text in (("en", "EN"), ("zh", "中文")):
        target = posixpath.relpath(route(key, slug), here) + "/"
        active = ' aria-current="page"' if key == lang else ""
        languages.append(f'<a href="{target}" lang="{LANGUAGES[key]}" hreflang="{LANGUAGES[key]}"{active}>{text}</a>')
    if section:
        content = f"""
        <h1>{label}</h1>
        <nav aria-label="{'规范目录' if zh else 'Guide'}">{''.join(links)}</nav>
        {command(zh) if slug == "quickstart" else ""}
        {''.join(rule(item, lang) for item in section["rules"])}"""
        brand = f'<a class="brand" href="{home}">pfgav<span>.</span></a>'
    else:
        content = f"""
        <h1>pfgav<span>.</span></h1>
        <p class="position">{'去中心化的软件工程治理。' if zh else 'Governance without centralization.'}</p>
        {command(zh)}
        <nav aria-label="{'规范目录' if zh else 'Guide'}">{''.join(links)}</nav>"""
        brand = ""
    if not slug or slug in ("quickstart", "architecture", "measurement"):
        title = "Praxis 0.4.0 · 整改计划与授权" if zh else "Praxis 0.4.0 · Plans and authorization"
        content += f'<p><a href="{REPOSITORY}/blob/{sha}/docs/empiricism/praxis.md">{title}</a></p>'
    if slug == "quickstart":
        hint = ("先离线检查计划与权限范围。写入由独立运维工具执行。" if zh else
                "Inspect the proposal offline. Only the separate operator can apply it.")
        content += f'<p>{hint}</p><p><code>pfgav preview plan.json</code></p>'
    if slug in ("measurement", "architecture", "quickstart"):
        destination = {"measurement": "measurement", "architecture": "execution", "quickstart": "README"}[slug]
        caption = {
            "measurement": ("Evidence formats and examples", "证据格式与示例"),
            "architecture": ("Authorized local repairs", "授权本地整改"),
            "quickstart": ("Empiricism acceptance and distribution", "Empiricism 验收与分发"),
        }[slug][zh]
        content += f'<p><a href="{REPOSITORY}/blob/{sha}/docs/empiricism/{destination}.md">{caption}</a></p>'
    if slug == "quickstart":
        reading = "离线审读文档与发行说明" if zh else "Review documents and release notes offline"
        content += f'<p><a href="{REPOSITORY}/blob/{sha}/docs/foundation/editorial.md">{reading}</a></p>'
        label = "自然调度与停止演练" if zh else "Scheduled evidence and shutdown drill"
        content += f'<p><a href="{REPOSITORY}/blob/{sha}/docs/empiricism/consolidation.md">{label}</a></p>'
        title = "跨账户批量审计与 Python API" if zh else "Multi-owner audits and Python API"
        content += f'<p><a href="{REPOSITORY}/blob/{sha}/docs/empiricism/generality.md">{title}</a></p>'
    docs = f"{REPOSITORY}/blob/{sha}/docs/foundation/README{'.zh-CN' if zh else ''}.md"
    return f"""<!doctype html>
<html lang="{LANGUAGES[lang]}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <meta name="source-revision" content="{sha}">
  <meta name="referrer" content="no-referrer">
  <title>{heading}</title>
  <link rel="stylesheet" href="{root}/style.css">
  <script src="{root}/copy.js" defer></script>
</head>
<body class="{'guide' if section else 'home'}">
  <header>
    {brand}
    <div class="language">{' / '.join(languages)}</div>
    <a href="{REPOSITORY}">GitHub <span aria-hidden="true">↗</span></a>
  </header>
  <main>{content}</main>
  <footer>
    <a href="{docs}">{'完整文档' if zh else 'Documentation'}</a>
    <a href="{REPOSITORY}/blob/{sha}/LICENSE_POLICY.md">{'软件' if zh else 'Code'} · AGPL-3.0-only
      <span>{'规范与文档' if zh else 'Text'} · CC BY-SA 4.0</span></a>
  </footer>
</body>
</html>
"""


def files(sha):
    spec = json.loads((ROOT / "pfgav/specification.json").read_text(encoding="utf-8"))
    for asset in ("style.css", "copy.js"):
        yield Path(asset), (ROOT / "site" / asset).read_text(encoding="utf-8")
    for lang in LANGUAGES:
        for section in [None, *spec["sections"]]:
            slug = section["id"] if section else ""
            if section and slug not in LINKS:
                raise ValueError("Invalid section slug")
            page = render(spec, lang, section, sha)
            yield Path(route(lang, slug)) / "index.html", re.sub(r" +\n", "\n", page)


def pages_files(output):
    """Publish only the generated pages. Keep unrelated documents in Git."""
    generated = set()
    for path, contents in files(PAGES_SHA):
        generated.add(path)
        if path.suffix == ".html":
            if re.search(r"{[{%]", contents.replace(PAGES_SHA, "")):
                raise ValueError("Unexpected Liquid markup in a page")
            contents = FRONT_MATTER + contents
        yield path, contents

    # Exclude whole unrelated directories. Catch stray files inside generated
    # subdirectories too, without walking or rewriting the historical archives.
    generated.add(Path("_config.yml"))
    directories = {parent for path in generated for parent in path.parents}
    excluded = []
    for directory in directories:
        parent = output / directory
        if parent.is_dir():
            for entry in parent.iterdir():
                name = entry.relative_to(output)
                if name not in generated and name not in directories:
                    excluded.append(name.as_posix())
    config = "# Generated by python scripts/build_site.py --pages\ntheme: null\n"
    config += "exclude:\n" + "".join(f"  - {json.dumps(name)}\n" for name in sorted(excluded))
    yield Path("_config.yml"), config


def build(output, sha=None, *, check=False):
    """With a revision, preview static HTML. Otherwise prepare native Pages."""
    mismatches = []
    for path, text in (files(sha) if sha else pages_files(output)):
        target = output / path
        if not target.resolve().is_relative_to(output.resolve()):
            raise ValueError("Output outside the site directory")
        if check:
            if not target.is_file() or target.read_bytes() != text.encode("utf-8"):
                mismatches.append(path.as_posix())
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8", newline="\n")
    if mismatches:
        raise SystemExit("Refresh with python scripts/build_site.py --pages: " + ", ".join(mismatches))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pages", action="store_true", help="generate native Pages sources in docs/")
    parser.add_argument("--check", action="store_true", help="check docs/ without writing")
    args = parser.parse_args()
    if args.pages or args.check:
        build(ROOT / "docs", check=args.check)
    else:
        build(ROOT / "_site", revision())
