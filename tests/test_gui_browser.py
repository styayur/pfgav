# SPDX-License-Identifier: AGPL-3.0-only
"""Optional interaction checks. Install Playwright and its Chromium browser to run them."""

from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import re
from threading import Thread

import pytest

from scripts.build_site import COMMAND, LINKS, build
from test_gui import batch_view, observed, viewer

playwright = pytest.importorskip("playwright.sync_api")


@pytest.fixture(scope="module")
def browser():
    with playwright.sync_playwright() as pw, pw.chromium.launch() as chromium:
        yield chromium


def fits(page):
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def test_workbench(browser, viewer, tmp_path):
    page = browser.new_page(viewport={"width": 375, "height": 812})
    page.set_default_timeout(4000)
    errors, calls = [], []
    page.on("pageerror", lambda error: errors.append(error))
    page.on("request", lambda request: calls.append((request.method, request.url)))
    url = f"http://127.0.0.1:{viewer.server_port}/"
    page.goto(url)
    page.get_by_text("No snapshot yet", exact=False).wait_for()
    fits(page)
    source = tmp_path / "local.json"
    source.write_text("invalid")
    page.click("#reload")
    page.get_by_text("Cannot verify", exact=False).wait_for()
    source.write_text(json.dumps(observed()))
    page.click("#reload")
    page.locator("#scope h1", has_text="example").wait_for()
    assert "Restricted" in page.locator("#scope").inner_text()
    fits(page)
    page.click('a[href="#repositories"]')
    page.fill("#query", "PUBLIC")
    assert page.locator("#results details").count() == 1
    page.select_option("#status", "RESTRICTED")
    assert page.locator("#results details").count() == 0
    page.fill("#query", "")
    page.click("#results summary")
    assert "https://api.github.com/repos/example/limited" in page.locator("#results").inner_text()
    fits(page)
    page.click('a[href="#evidence"]')
    assert "Snapshot digest" in page.locator("#evidence").inner_text()
    page.click('a[href="#policies"]')
    page.locator("#policies summary").first.click()
    assert "Verification" in page.locator("#policies").inner_text()
    page.click('a[href="#pgi"]')
    assert page.locator("#pgi .row").count() == 10
    page.locator("#pgi summary").first.click()
    assert "Credibility" in page.locator("#pgi").inner_text()
    assert "Evidence gaps" in page.locator("#pgi").inner_text()
    fits(page)
    page.click("#info")
    page.locator("dialog").wait_for()
    page.keyboard.press("Escape")
    assert not page.locator("dialog").is_visible()
    page.route("**/policies", lambda route: route.fulfill(json={"invalid": True}))
    page.click("#reload")
    page.locator("#scope h1", has_text="example").wait_for()
    assert page.locator("#pgi .row").count() == 10
    page.route("**/snapshot", lambda route: route.abort())
    page.click("#reload")
    page.get_by_text("Could not load", exact=False).wait_for()
    assert not page.locator("#pgi").is_visible()
    assert page.locator("#results details").count() == 0
    assert not errors and all(method == "GET" and link.startswith(url) for method, link in calls)
    page.close()


def check_site(browser, url, revision):
    errors = []
    context = browser.new_context()
    try:
        context.grant_permissions(["clipboard-read", "clipboard-write"], origin=url)
        page = context.new_page()
        page.on("pageerror", lambda error: errors.append(error))
        page.on("response", lambda response: errors.append(response.status)
                if response.status >= 400 and response.request.resource_type in
                {"document", "stylesheet", "script"} else None)
        page.set_default_timeout(12000)

        def verify(path, locale):
            assert page.url == url + path
            assert page.locator('meta[name="source-revision"]').get_attribute("content") == revision
            assert page.locator("html").get_attribute("lang") == ("zh-CN" if locale else "en")
            assert page.locator("nav").get_attribute("aria-label")
            assert page.evaluate("document.styleSheets.length > 0")
            fits(page)

        for width in [320, 1280]:
            page.set_viewport_size({"width": width, "height": 800})
            for locale in ["", "zh/"]:
                page.goto(url + locale)
                verify(locale, locale)
                assert page.locator("#command").inner_text() == COMMAND
                page.get_by_role("button", name="复制" if locale else "Copy").click()
                assert page.evaluate("navigator.clipboard.readText()") == COMMAND
                page.keyboard.press("Tab")
                assert page.evaluate("document.activeElement.tagName") == "SUMMARY"
                page.keyboard.press("Enter")
                assert page.locator(".hint[open]").count() == 1
                for slug in LINKS:
                    page.click(f'nav a[href="{slug}/"]')
                    verify(locale + slug + "/", locale)
                    page.locator("article summary").first.click()
                    fits(page)
                    page.click(".language a:not([aria-current])")
                    other = "" if locale else "zh/"
                    verify(other + slug + "/", other)
                    page.goto(url + locale)
        assert not errors
    finally:
        context.close()


def test_site_navigation_and_copy(browser, tmp_path):
    build(tmp_path / "pfgav", "a" * 40)
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=tmp_path)) as web:
        thread = Thread(target=web.serve_forever, daemon=True)
        thread.start()
        try:
            check_site(browser, f"http://127.0.0.1:{web.server_port}/pfgav/", "a" * 40)
        finally:
            web.shutdown()
            thread.join()


def test_public_pages(browser):
    """Opt in explicitly after the corresponding Pages deployment succeeds."""
    revision = os.environ.get("PFGAV_CHECK_PAGES_SHA")
    if revision is None:
        pytest.skip("public HTTPS check requires an explicit deployed revision")
    assert re.fullmatch("[0-9a-f]{40}", revision)
    check_site(browser, "https://styayur.github.io/pfgav/", revision)


def test_batch_filters_and_evidence(browser, viewer, batch_view):
    page = browser.new_page(viewport={"width": 320, "height": 812})
    page.set_default_timeout(5000)
    calls, errors = [], []
    page.on("pageerror", lambda error: errors.append(error))
    page.on("request", lambda request: calls.append((request.method, request.url)))
    url = f"http://127.0.0.1:{viewer.server_port}/"
    page.goto(url)
    page.locator("#scope h1", has_text="Batch audit").wait_for()
    results = page.locator("#results")
    assert "4 of 4" in page.locator("#count").inner_text()
    assert "No snapshot" in results.inner_text()
    fits(page)
    page.select_option("#portfolio", "desktop")
    page.select_option("#metric", "M01")
    page.select_option("#finding", "FAIL")
    assert results.locator("article").count() == 1
    assert "octo/unprotected" in results.inner_text()
    results.get_by_role("button", name="Inspect M01").click()
    assert "octo/unprotected" in page.locator("#scope").inner_text()
    assert "Failed units" in page.locator("#pgi details[open]").inner_text()
    page.locator("#pgi details[open] details summary").click()
    assert "https://api.github.com/repos/octo/unprotected" in page.locator("#pgi").inner_text()
    fits(page)
    page.click('a[href="#evidence"]')
    assert batch_view["digest"] in page.locator("#evidence").inner_text()
    assert batch_view["results"][0]["snapshot"]["digest"] in page.locator("#evidence").inner_text()
    page.click('a[href="#repositories"]')
    assert results.locator("article").count() == 1
    page.click("#clear")
    page.select_option("#metric", "M04")
    page.select_option("#finding", "GAP")
    page.fill("#query", "VERIFIED")
    results.get_by_role("button", name="Inspect M04").click()
    assert "Conditional requests" in page.locator("#pgi details[open]").inner_text()
    page.click('a[href="#repositories"]')
    page.set_viewport_size({"width": 1280, "height": 900})
    page.click("#clear")
    page.select_option("#metric", "M07")
    page.select_option("#finding", "FAIL")
    assert results.locator("article").count() == 1
    results.get_by_role("button", name="Inspect M07").click()
    assert "1 / 1" in page.locator("#pgi details[open]").inner_text()
    fits(page)
    page.click('a[href="#repositories"]')
    page.click("#clear")
    page.select_option("#status", "UNKNOWN")
    assert results.locator("article").count() == 1 and "octo/skipped" in results.inner_text()
    page.route("**/snapshot", lambda route: route.fulfill(status=422))
    page.click("#reload")
    page.get_by_text("Cannot verify", exact=False).wait_for()
    assert "octo/" not in page.locator("body").text_content()
    assert not errors and all(method == "GET" and link.startswith(url) for method, link in calls)
    page.close()


def test_remediation_preview(browser, tmp_path):
    from pfgav.gui import server
    from pfgav.praxis import proposal
    from test_praxis import finding

    path = tmp_path / "status.json"
    proposal_data = proposal(**dict(finding(), text="<script>throw Error()</script>"))
    path.write_text(json.dumps(dict(plan=proposal_data, events=[
        dict(event="WAIT_CI", previous=None, at=proposal_data["observed"])])))
    with server(tmp_path / "absent", 0, path) as httpd:
        thread = Thread(target=httpd.serve_forever)
        thread.start()
        try:
            page = browser.new_page()
            errors = []
            page.on("pageerror", lambda error: errors.append(error))
            page.goto(f"http://127.0.0.1:{httpd.server_port}/#remediation")
            for width in (320, 1280):
                page.set_viewport_size({"width": width, "height": 800})
                view = page.locator("#remediation")
                assert "<script>" in view.locator("pre").inner_text()
                assert "WAIT_CI" in view.inner_text() and view.locator("button").count() == 0
                assert not view.locator("script").count()
                view.locator("summary").click()
                fits(page)
            assert not errors
            page.close()
        finally:
            httpd.shutdown()
            thread.join()
