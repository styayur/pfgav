# SPDX-License-Identifier: AGPL-3.0-only
"""F10. Exercise a standalone static product with and without a public observer."""

from functools import partial
from hashlib import sha256
from http.server import HTTPServer, SimpleHTTPRequestHandler
import os
from pathlib import Path
import subprocess
import sys
from threading import Thread
from urllib.request import ProxyHandler, build_opener

from pfgav import cli, github


# Executed by the product's own interpreter in isolated mode without site packages.
NATIVE = """
import importlib.util
from pathlib import Path
import sys
from zipfile import ZipFile, ZipInfo

assert importlib.util.find_spec('pfgav') is None
target = Path(sys.argv[1])
title = Path('title.txt').read_text(encoding='utf-8').strip()
if not title.isalnum():
    sys.exit('unsafe title')
html = f'<!doctype html><title>{title}</title>'.encode()
assert html.endswith(b'</title>')
with ZipFile(target / 'release.zip', 'w') as z:
    z.writestr(ZipInfo('index.html'), html)
with ZipFile(target / 'release.zip') as z:
    assert z.testzip() is None and z.namelist() == ['index.html']
    (target / 'public').mkdir()
    (target / 'public/index.html').write_bytes(z.read('index.html'))
"""


def serve(site):
    handler = partial(SimpleHTTPRequestHandler, directory=str(site))
    with HTTPServer(("127.0.0.1", 0), handler) as server:
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True)
        thread.start()
        try:
            with build_opener(ProxyHandler({})).open(
                f"http://127.0.0.1:{server.server_port}/", timeout=5
            ) as response:
                assert response.status == 200
                return response.read()
        finally:
            server.shutdown()
            thread.join()


def test_product_survives_removal_without_a_shared_gate(tmp_path, monkeypatch):
    product = tmp_path / "product"
    product.mkdir()
    (product / "native.py").write_text(NATIVE, encoding="utf-8")
    source = product / "title.txt"
    source.write_text("Example", encoding="utf-8")
    monkeypatch.chdir(product)

    def observe(path, tag):
        if path == "/repos/example/portal":
            return dict(name="portal", id=1, owner=dict(login="example", id=2),
                        default_branch="main", private=False, visibility="public", archived=False), None
        assert path == "/repos/example/portal/branches/main"
        return dict(name="main", commit=dict(sha="f" * 40), protected=True), None

    def release(mode):
        target = tmp_path / mode
        target.mkdir()
        proc = subprocess.run(
            [sys.executable, "-I", "-S", "native.py", str(target)], cwd=product,
            env={k: v for k, v in os.environ.items() if k.upper() in {"SYSTEMROOT", "WINDIR"}},
            capture_output=True, timeout=20,
        )
        if mode == "invalid":
            assert proc.returncode != 0 and b"unsafe title" in proc.stderr
            assert not (target / "release.zip").exists() and not (target / "public").exists()
            return
        assert proc.returncode == 0, proc.stderr
        html = serve(target / "public")
        assert html == b"<!doctype html><title>Example</title>"
        return sha256((target / "release.zip").read_bytes()).hexdigest(), html

    monkeypatch.setattr(cli, "GitHub", lambda budget: github.GitHub(budget, observe))
    assert cli.main(["init", "example/portal"]) == cli.main(["audit"]) == 0
    attached = release("attached")
    cli.CONFIG.unlink()
    cli.SNAPSHOT.unlink()
    Path(".pfgav").rmdir()
    assert {p.name for p in product.iterdir()} == {"native.py", "title.txt"}
    assert release("detached") == attached
    source.write_text("<invalid>", encoding="utf-8")
    release("invalid")
