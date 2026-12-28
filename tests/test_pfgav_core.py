# SPDX-License-Identifier: AGPL-3.0-only
import json
from datetime import timedelta
from email.message import Message
from io import BytesIO
from urllib.error import HTTPError

import pytest

from pfgav import core, github, measurement

TAG = 'W/"' + "a" * 64 + '"'


def item(rid=1):
    return dict(id=rid, owner={"id": 7, "login": "Ada"}, name=f"repo{rid}",
                private=False, visibility="public", archived=False, default_branch="main",
                description="private metadata must not enter evidence")


def head():
    return {"name": "main", "protected": True, "commit": {"sha": "b" * 40}}


def transport(path, tag):
    if "/branches/" in path:
        return head(), TAG
    return (item() if path.startswith("/repos/") else [item()]), None


@pytest.fixture
def audit():
    def run(transport=transport, budget=60, **options):
        return core.audit(github.GitHub(budget, transport), "Ada", **options)
    return run


def test_pagination_and_private_isolation(audit):
    def pages(path, tag):
        if path.endswith("page=1"):
            return [item(n) for n in range(1, 101)], None
        if path.endswith("page=2"):
            private = dict(item(102), private=True, name="undisclosed")
            return [item(101), private, {"name": "undisclosed"}], None
        return transport(path, tag)

    result = audit(pages, budget=110)
    assert result["requests"] == 103
    assert result["coverage"] == {"verified": 101, "total": 101, "complete": False}
    assert result["status"] == "PARTIAL"
    assert "undisclosed" not in json.dumps(result)
    assert "metadata" not in json.dumps(result)


def test_config_subset_only_requests_bound_repositories(audit):
    paths = []

    def bound(path, tag):
        paths.append(path)
        return transport(path, tag)

    assert audit(bound, expected={"repo1": 1})["status"] == "PASS"
    assert paths == ["/repos/Ada/repo1", "/repos/Ada/repo1/branches/main"]
    for scope in ({"other": 1}, {"repo1": 2}):
        result = audit(expected=scope, exact=True)
        assert result["status"] == "BLOCKED"
        assert result["repositories"] == []
        assert result["requests"] == 1
    with pytest.raises(ValueError):
        audit(expected={"a": 2, "b": 2})
    with pytest.raises(ValueError):
        audit(expected={"a": 2}, profiles={"b": "software"})


def test_failed_head_does_not_erase_independent_facts(audit, monkeypatch):
    monkeypatch.setattr(github.time, "sleep", lambda _: None)

    def unreliable(path, tag):
        if path.startswith("/users/"):
            return [item(), item(2)], None
        if "repo1" in path:
            raise github.Unavailable("network")
        return transport(path, tag)

    result = audit(unreliable)
    assert result["requests"] == 4
    assert result["governance"] == "DEGRADED"
    assert [r["status"] for r in result["repositories"]] == ["UNKNOWN", "PASS"]
    assert result["coverage"]["verified"] == 1
    assert result["pgi"]["coverage"] == 0 and all(v is None for v in result["pgi"]["maturity"].values())


@pytest.mark.parametrize("status,expected,reason", [
    (401, "RESTRICTED", "restricted"),
    (403, "RESTRICTED", "restricted"),
    (429, "PARTIAL", "rate_limit"),
    (404, "PARTIAL", "unavailable"),
    (301, "BLOCKED", "redirect"),
    (503, "PARTIAL", "network"),
])
def test_anonymous_http_get_errors(audit, status, expected, reason, monkeypatch):
    class Offline:
        def open(self, req, timeout):
            assert timeout > 0
            assert req.full_url == "https://api.github.com/repos/Ada/repo1"
            assert req.get_method() == "GET"
            assert not req.has_header("Authorization")
            raise HTTPError(req.full_url, status, "undisclosed", Message(), BytesIO(b"undisclosed"))

    monkeypatch.setenv("GITHUB_TOKEN", "undisclosed")
    monkeypatch.setattr(github, "build_opener", lambda _: Offline())
    result = audit(github.request, repo="repo1")
    assert result["status"] == expected and result["issues"] == [reason]
    assert result["requests"] == (2 if status == 503 else 1)
    assert "undisclosed" not in json.dumps(result)


def test_budget_and_rate_limit_are_separate(audit):
    def throttled(path, tag):
        if path.startswith("/users/"):
            return [item(), item(2)], None
        raise github.Unavailable("rate_limit")

    limited = audit(throttled)
    assert limited["requests"] == 2 and limited["pgi"]["coverage"] == 0
    assert limited["issues"] == ["rate_limit"]
    cut = audit(budget=1)
    assert cut["status"] == "PARTIAL" and cut["issues"] == ["budget"]
    assert cut["pgi"]["metrics"][6]["state"] == "FAIL"


def test_only_reuse_revalidated_branch_with_same_inputs(audit, tmp_path, monkeypatch):
    path = tmp_path / "cache.json"
    path.write_text(json.dumps(audit()))

    def revalidate(endpoint, tag):
        if tag:
            assert tag == TAG and endpoint.endswith("/branches/main")
            return github.UNCHANGED, tag
        return transport(endpoint, tag)

    result = audit(revalidate, cache=path)
    assert result["reused"] == 1 and result["repositories"][0]["sha"] == "b" * 40
    assert audit(revalidate, cache=path, budget=45)["reused"] == 0
    assert audit(revalidate, cache=path, repo="repo1", profiles={"repo1": "software"})["reused"] == 0
    assert audit(transport, cache=path)["reused"] == 0

    def failure(endpoint, tag):
        if tag:
            raise github.Unavailable("restricted")
        return transport(endpoint, tag)

    result = audit(failure, cache=path)
    assert result["status"] == "RESTRICTED" and result["reused"] == 0
    assert result["repositories"][0]["sha"] is None
    later = core.now() + timedelta(days=1)
    monkeypatch.setattr(core, "now", lambda: later)
    with pytest.raises(ValueError):
        core.load_snapshot(path)
    assert audit(revalidate, cache=path)["reused"] == 0


@pytest.mark.parametrize("corruption", ["status", "source", "private", "summary", "duplicate"])
def test_reject_tampered_snapshot_even_with_recomputed_digest(audit, tmp_path, corruption):
    data = audit()
    del data["digest"]
    row = data["repositories"][0]
    if corruption == "status":
        row["status"] = "FAIL"
    elif corruption == "source":
        row["source"] = "https://example.org/private"
    elif corruption == "private":
        row["token"] = "undisclosed"
    elif corruption == "summary":
        data["pgi"]["coverage"] = 100
    else:
        data["repositories"].append(row)
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(dict(data, digest=core.digest(data))))
    with pytest.raises(ValueError):
        core.load_snapshot(path)


def test_pgi_and_reviewed_profiles(audit):
    assert audit()["pgi"]["metrics"][0]["state"] == "UNKNOWN"
    result = audit(repo="repo1", profiles={"repo1": "software"})
    assert result["pgi"]["risks"] == [] and result["pgi"]["maturity"]["P01"] == 100
    assert result["pgi"]["coverage"] == 20 and len(result["pgi"]["gaps"]) == 8

    def unprotected(path, tag):
        return (dict(head(), protected=False), None) if "/branches/" in path else transport(path, tag)

    bad = audit(unprotected, repo="repo1", profiles={"repo1": "static-site"})
    assert bad["status"] == "BLOCKED" and bad["governance"] == "PASS"
    assert bad["pgi"]["risks"] == ["P01"] and bad["pgi"]["maturity"]["P01"] == 0
    assert bad["assurance"] == "UNKNOWN"
    assert measurement.summarize(dict.fromkeys(measurement.PRINCIPLES, "UNKNOWN")) == {
        "coverage": 0, "score": None, "interval": [0, 100],
    }


def test_independent_external_blocker_and_release(audit, tmp_path, monkeypatch):
    collected = core.now()
    case = dict(repository_id=1, advisory="GHSA-rr9w-vmjp-9cg9", gate="G7",
                observed_at=(collected - timedelta(hours=20)).strftime("%Y-%m-%dT%H:%M:%SZ"), run_id=1)
    result = audit(blockers=[case])
    assert result["status"] == result["assurance"] == result["gates"]["G7"] == "BLOCKED"
    assert result["external_blockers"] == "EXTERNAL_BLOCKER"
    assert result["release_eligibility"] == "UNKNOWN"
    assert result["governance"] == "PASS" and result["coverage"]["complete"]
    path = tmp_path / "evidence.json"
    path.write_text(json.dumps(result))
    assert core.load_snapshot(path) == result
    foundation = dict.fromkeys(core.FOUNDATION, "PASS")
    assert core.verdicts(result["gates"], foundation)["release_eligibility"] == "ELIGIBLE"
    foundation["F8"] = "FAIL"
    assert core.verdicts(result["gates"], foundation)["release_eligibility"] == "BLOCKED"
    with pytest.raises(ValueError):
        audit(blockers=[dict(case, repository_id=2)])
    with pytest.raises(ValueError):
        audit(blockers=[dict(case, observed_at="2000-01-01T00:00:00Z")])
    # Repackaging a 20-hour old observation cannot extend its validity another day.
    monkeypatch.setattr(core, "now", lambda: collected + timedelta(hours=4))
    with pytest.raises(ValueError):
        core.load_snapshot(path)
