"""Stage a static disclosure page without injecting scripts or editing the source tree."""
import hashlib
import html
import json
import os
from pathlib import Path
import re
import subprocess
from urllib.parse import quote


def stage(directory, repo, sha, files):
    if not re.fullmatch(r"styayur/[\w.-]+", repo) or not re.fullmatch("[a-f0-9]{40}", sha):
        raise ValueError("invalid public revision")
    root = "https://github.com/" + repo
    tree = root + "/tree/" + sha
    links = [("Source · 源码 " + sha[:12], tree), ("Repository · 仓库", root)]
    for path in sorted(files):
        if re.fullmatch(r"(?i)(?:licen[cs]e(?:s|[-.][\w.-]+)?|copying(?:\.\w+)?|notice(?:\.\w+)?|"
                        r"third[-_]party[\w.-]*|attributions?\.json|data-sources\.md|licensing\.(?:json|md)|application-license\.md|security\.md|docs/third-party-notices\.md)", path):
            links.append((path, tree + "/" + quote(path)))
    links.extend([("Releases · 发行说明", root + "/releases"), ("Security · 安全", root + "/security")])
    info = directory / "source-info.html"
    index = directory / "index.html"
    receipt = directory / "source-info.json"
    styles = directory / "source-info.css"
    if index.is_symlink() or any(p.is_symlink() or p.exists() for p in (info, receipt, styles)):
        raise ValueError("unsafe site path or conflicting disclosure")
    data = index.read_bytes()
    ends = list(re.finditer(b"(?i)</body\\s*>", data))
    if len(ends) != 1:
        raise ValueError("expected one body")
    # Host pages may forbid style attributes under default-src 'self'.
    stylesheet = '<link rel="stylesheet" href="./source-info.css">'
    anchor = (stylesheet + '<a class="pfgav-source-link" href="./source-info.html" '
              'aria-label="Source and licenses · 源码与许可" title="Source and licenses · 源码与许可">i</a>').encode()
    styles.write_text('a.pfgav-source-link{position:fixed;right:8px;'
                      'bottom:calc(8px + env(safe-area-inset-bottom));z-index:30;display:grid;place-items:center;'
                      'width:24px;height:24px;border-radius:50%;background:#253142dc;color:white;'
                      'text-decoration:none;font:italic bold 16px Georgia,serif}\n'
                      'body.pfgav-source-info{max-width:44rem;margin:5vh auto;padding:1rem;'
                      'font:1rem/1.8 system-ui;overflow-wrap:anywhere}body.pfgav-source-info a{color:#185b89}\n',
                      encoding="utf8")
    at = ends[0].start()
    updated = data[:at] + anchor + data[at:]
    body = "".join(f'<li><a href="{html.escape(url)}">{html.escape(text)}</a></li>' for text, url in links)
    info.write_text('<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">'
                    f'<title>Source · 源码与许可</title>{stylesheet}<body class="pfgav-source-info">'
                    f'<main><a href="./">← {repo}</a><h1>Source · 源码与许可</h1><code>{sha}</code><ul>{body}</ul>'
                    '<p>Check individual terms for third-party materials. 第三方材料按各自条款使用。</p></main>',
                    encoding="utf8")
    index.write_bytes(updated)
    receipt.write_text(json.dumps(dict(repository=repo, commit=sha, source=tree,
                                       indexSha256=hashlib.sha256(updated).hexdigest())), encoding="utf8")


if __name__ == "__main__":
    repo = os.environ["GITHUB_REPOSITORY"]
    scope = json.loads((Path(__file__).resolve().parents[1] / "policy/observation-scope.json").read_bytes())
    if (os.environ["VISIBILITY"] != "public" or repo.split("/")[-1] in {"styayur", "styayur.github.io"}
            or scope.get(repo.split("/")[-1]) != int(os.environ["REPO_ID"])):
        raise SystemExit("unadmitted site")
    sha = os.environ["GITHUB_SHA"]
    if subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip() != sha:
        raise SystemExit("wrong checkout")
    files = subprocess.check_output(["git", "ls-tree", "--name-only", "HEAD"], text=True).splitlines()
    files.extend(subprocess.check_output(["git", "ls-tree", "--name-only", "HEAD", "--",
                                          "docs/third-party-notices.md"], text=True).splitlines())
    stage(Path(os.environ["SITE_DIR"]), repo, sha, files)
