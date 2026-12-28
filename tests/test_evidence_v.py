from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import sys
import zipfile

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import automation_health
import evidence_v as v
import member_evidence as me

TIME = "2026-12-28T10:00:00Z"
NOW = v.instant(TIME)


def test_dispatch_does_not_repair_push():
    w = dict(id=1, name="ci", path="ci.yml", state="active")
    run = dict(workflow_id=1, head_sha="s", id=9, event="workflow_dispatch", created_at=TIME,
               conclusion="success")
    for event in ("workflow_dispatch", "repository_dispatch", "schedule", "release", "deployment"):
        result = automation_health.classify(w, [dict(run, event=event)], "s", {"push": True}, NOW)
        assert "head_push_not_observed" in result["signals"]
    bad = dict(run, id=2, event="push", conclusion="failure")
    result = automation_health.classify(w, [bad, run], "s", {"push": True}, NOW)
    assert result["head_failed"] and result["head_event_run"] == 2


def test_evidence():
    subject = v.node("Artifact", "1", {"id": 1}, "test", TIME)
    fact = v.node("EvidenceReceipt", "2", dict(rule="security", state="VERIFIED",
                  binding=subject["digest"]), "test", TIME, [subject["id"]], validity=1)
    v.index([subject, fact])
    def decide(rows, now=NOW):
        return v.decision(subject, ["security"], rows, now)["state"]
    assert decide([]) == "UNKNOWN"
    assert decide([fact]) == "VERIFIED"
    assert decide([fact], v.instant("2026-12-29T10:00:00Z")) == "EXPIRED"
    with pytest.raises(ValueError):
        v.index([fact])
    with pytest.raises(ValueError):
        v.index([subject, dict(fact, visibility="PRIVATE")])
    fact["value"]["binding"] = "another"
    assert decide([fact]) == "FAILED"
    with pytest.raises(ValueError):
        v.index([subject, fact])


def test_transition_requires_disposition_evidence():
    risk = v.node("HistoricalRisk", "apk", {"state": "ACTIVE_RISK"}, "test", TIME)
    fact = v.node("EvidenceReceipt", "hold", dict(rule="risk:QUARANTINED", state="VERIFIED",
                  binding=risk["digest"]), "test", TIME, [risk["id"]])
    graph = v.index([risk, fact])
    assert v.transition(risk, "QUARANTINED", [fact["id"]], graph, NOW)["previous"] == risk["digest"]
    with pytest.raises(ValueError):
        v.transition(risk, "RESOLVED", [fact["id"]], graph, NOW)


def test_interruption_and_poisoned_cache(tmp_path):
    expected = sha256(b"test").hexdigest()
    class Broken(BytesIO):
        def read(self, n):
            if self.tell():
                raise OSError("interrupted")
            return super().read(n)
    with pytest.raises(OSError):
        v.cas(tmp_path, Broken(b"te"), expected)
    assert not [p for p in tmp_path.rglob("*") if p.is_file()]
    path, hit = v.cas(tmp_path, BytesIO(b"test"), expected)
    assert not hit
    path.write_bytes(b"corrupt")
    with pytest.raises(ValueError):
        v.cas(tmp_path, BytesIO(b"other"), expected)
    path, hit = v.cas(tmp_path, BytesIO(b"test"), expected)
    with ThreadPoolExecutor(3) as pool:
        assert all(pool.map(lambda _: v.cas(tmp_path, BytesIO(), expected)[1], range(10)))
    assert path.read_bytes() == b"test"


def test_nested_and_partial(tmp_path):
    buf = BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("package.json", '{"name":"demo","version":"1"}')
    p = tmp_path / "a.zip"
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("a.zip", buf.getvalue())
        z.writestr("A.Zip", buf.getvalue())
    with pytest.raises(ValueError):
        me.inspect(p, p.name, me.sha(p))
    row = me.inspect(p, p.name, me.sha(p), strict=False)
    assert len(row["componentEvidence"]) == 2
    assert row["manifest"] == row["componentCoverage"] == "UNKNOWN"
    with zipfile.ZipFile(p, "a") as z:
        z.writestr("../unsafe", "x")
    with pytest.raises(ValueError):
        me.inspect(p, p.name, me.sha(p), strict=False)
