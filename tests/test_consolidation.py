# SPDX-License-Identifier: AGPL-3.0-only
import json
from threading import Barrier

import pytest

from pfgav import core, github, schedule
from scripts import stop_benchmark
from test_pfgav_core import item, transport


def test_parallel_shared_budget_and_order():
    barrier = Barrier(3, timeout=4)

    def read(path, tag):
        if path.startswith("/users"):
            return [item(i) for i in range(1, 9)], None
        barrier.wait()
        return transport(path, tag)

    data = core.audit(github.GitHub(4, read), "Ada", workers=3)
    assert data["requests"] == 4 and data["issues"] == ["budget"]
    assert [r["id"] for r in data["repositories"]] == list(range(1, 9))
    assert data["coverage"]["verified"] == 3
    with pytest.raises(ValueError):
        core.audit(github.GitHub(), "Ada", workers=True)


@pytest.mark.parametrize("change,state", [
    ({}, "PASS"), ({"event": "workflow_dispatch"}, "UNKNOWN"),
    ({"run_attempt": 2}, "FAIL"), ({"head_sha": "f"*40}, "UNKNOWN"),
    ({"workflow_id": 5}, "UNKNOWN"), ({"conclusion": "failure"}, "FAIL"),
    ({"status": "in_progress"}, "UNKNOWN"), ({"run_started_at": None}, "UNKNOWN")])
def test_natural_slot(change, state):
    snap = core.audit(github.GitHub(2, transport), "Ada")
    stamp = snap["observed_at"]
    run = dict(id=41, workflow_id=42, event="schedule", head_sha="b"*40, run_attempt=1,
               run_started_at=stamp, status="completed", conclusion="success",
               repository=dict(id=1, full_name="Ada/repo1", private=False))
    run.update(change)
    result, proof = schedule.collect(github.GitHub(2, lambda *_: (run, None)), snap, 42, 41, stamp, 60)
    assert result["metric"]["state"] == state
    assert len(proof["receipts"]) == int(state != "UNKNOWN")
    assert (result["status"] == "PASS") == (state == "PASS")


def test_shutdown_port_refusal(tmp_path):
    path = tmp_path / "live.json"
    path.write_text(json.dumps(core.audit(github.GitHub(2, transport), "Ada")))
    result = stop_benchmark.drill(path)
    assert result["passed"] and result["stopped"] and result["elapsed_ms"] <= 2000
