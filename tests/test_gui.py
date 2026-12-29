# SPDX-License-Identifier: AGPL-3.0-only

import http.client
import json
from threading import Thread

import pytest

from pfgav.core import audit, digest
from pfgav.github import GitHub, Unavailable
from pfgav.gui import server


@pytest.fixture
def viewer(tmp_path):
    with server(tmp_path / "local.json", 0) as httpd:
        assert httpd.server_address[0] == "127.0.0.1"
        thread = Thread(target=httpd.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True)
        thread.start()
        try:
            yield httpd
        finally:
            httpd.shutdown()
            thread.join()


def request(viewer, path="/", method="GET", **headers):
    client = http.client.HTTPConnection(*viewer.server_address, timeout=5)
    try:
        client.request(method, path, headers=headers)
        response = client.getresponse()
        return response.status, response.headers, response.read()
    finally:
        client.close()


def observed():
    def transport(path, etag):
        if "/branches/" in path:
            if "/limited/" in path:
                raise Unavailable("restricted")
            return {"name": "main", "commit": {"sha": "a" * 40}, "protected": True}, None
        name = path.rsplit("/", 1)[1]
        return {
            "name": name, "id": 1 if name == "public" else 2,
            "owner": {"login": "example", "id": 10}, "visibility": "public",
            "private": False, "default_branch": "main", "archived": False,
            "description": "PRIVATE_UNRELATED_TEXT",
        }, None

    return audit(GitHub(transport=transport), "example", expected={"public": 1, "limited": 2})


@pytest.fixture
def batch_view(tmp_path):
    from pfgav import portfolio

    names = ["unprotected", "verified", "partial", "skipped"]
    projects = [dict(target="octo/" + name, repository_id=i, profile="software")
                for i, name in enumerate(names, 1)]
    plan = dict(schema=portfolio.PLAN, max_gets=5, portfolios=[
        dict(name="desktop", projects=projects[:2]), dict(name="tools", projects=projects[2:])])

    def transport(path, etag):
        name = path.split("/")[3]
        rid = names.index(name) + 1
        if "/branches/" in path:
            return {"name": "main", "commit": {"sha": "a" * 40},
                    "protected": rid == 2}, '"' + "b" * 40 + '"'
        return {"name": name, "id": rid, "owner": {"login": "octo", "id": 10},
                "visibility": "public", "private": False, "archived": False,
                "default_branch": "main"}, None

    data = portfolio.batch(plan, transport=transport)
    (tmp_path / "local.json").write_text(json.dumps(data))
    return data


def test_batch_projection_keeps_unknown_and_drops_revalidation_data(viewer, batch_view):
    original = json.dumps(batch_view)
    status, _, body = request(viewer, "/snapshot")
    assert status == 200
    assert not any(key in body for key in (b'"binding"', b'"etag"', b'"inputs"'))
    result = json.loads(body)
    assert result["digest"] == batch_view["digest"]
    assert result["results"][3]["snapshot"] is None
    assert result["results"][0]["snapshot"]["pgi"]["risks"] == ["P01"]
    assert json.dumps(batch_view) == original


def test_public_snapshot_or_empty(viewer, tmp_path):
    assert request(viewer, "/snapshot")[0] == 204
    path = tmp_path / "local.json"
    data = observed()
    path.write_text(json.dumps(data))
    status, headers, body = request(viewer, "/snapshot")
    assert status == 200
    assert headers["Content-Type"].startswith("application/json")
    assert b"PRIVATE_UNRELATED_TEXT" not in body
    snapshot = json.loads(body)
    assert "inputs" not in snapshot
    assert all(not row.keys() & {"etag", "binding"} for row in snapshot["repositories"])
    assert snapshot["status"] == "RESTRICTED"
    assert snapshot["pgi"] == data["pgi"]
    assert snapshot["repositories"][1]["status"] == "RESTRICTED"
    assert path.read_text() == json.dumps(data)


def test_deny_malformed_or_unexpected_content(viewer, tmp_path):
    path = tmp_path / "local.json"
    data = observed()
    data.pop("digest")
    data["token"] = "PRIVATE_TEXT"
    data["digest"] = digest(data)
    for raw in ["PRIVATE_TEXT", json.dumps(data)]:
        path.write_text(raw)
        status, _, body = request(viewer, "/snapshot")
        assert status == 422 and body == b""


def test_only_fixed_local_routes(viewer):
    for path in ["/", "/app.js", "/app.css", "/policies"]:
        status, headers, body = request(viewer, path)
        assert status == 200 and body
        assert "frame-ancestors 'none'" in headers["Content-Security-Policy"]
        assert headers["Cache-Control"] == "no-store"
        assert "Access-Control-Allow-Origin" not in headers
    assert request(viewer, "/", method="HEAD")[2] == b""
    for path in ["/../local.json", "/local.json", "/snapshot?path=local.json", "/.git/config"]:
        assert request(viewer, path)[0] == 404
    for header in [{"Origin": "http://example.org"}, {"Host": "example.org"}, {"Sec-Fetch-Site": "cross-site"}]:
        assert request(viewer, "/snapshot", **header)[0] == 403
    for method in ["POST", "PUT", "DELETE", "OPTIONS", "PATCH"]:
        assert request(viewer, "/snapshot", method=method)[0] == 501
