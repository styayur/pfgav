# SPDX-License-Identifier: AGPL-3.0-only
import json
from pathlib import Path

import pytest

from pfgav import cli, github


@pytest.fixture
def run(tmp_path, monkeypatch, capsys):
    def fake(path, tag):
        if "denied" in path:
            raise github.Unavailable("restricted")
        if "/branches/" in path:
            return {"name": "default", "commit": {"sha": "e" * 40}, "protected": False}, None
        item = dict(id=4, name="tool", owner={"id": 3, "login": "ada"}, archived=False,
                    default_branch="default", private=False, visibility="public")
        return ([item] if path.startswith("/users/") else item), None

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "GitHub", lambda budget: github.GitHub(budget, fake))

    def command(*args, exit_code=0):
        assert cli.main([*args, "--json"]) == exit_code
        return json.loads(capsys.readouterr().out)

    return command


def write(name, data):
    Path(name).write_text(json.dumps(data), encoding="utf-8")


def test_init_and_local_workflow(run, capsys):
    assert run("init")["repositories"] == {}
    empty = cli.CONFIG.read_bytes()
    assert run("init", "ada", exit_code=2)["status"] == "INVALID"
    assert empty == cli.CONFIG.read_bytes()
    assert run("audit", exit_code=2)["status"] == "INVALID"
    assert not cli.SNAPSHOT.exists()
    assert run("discover", "ada")["repositories"] == {"tool": 4}
    assert run("init", "ada", "--output", "review.json")["requests"] == 1
    result = run("audit", "--config", "review.json")
    assert result["requests"] == 2
    assert run("report") == result
    assert run("verify")["digest"] == result["digest"]
    assert run("score")["interval"] == [10, 100]
    assert run("doctor")["status"] == "PASS"
    assert cli.main(["report"]) == 0
    human = capsys.readouterr().out
    assert "PASS" in human and "Assurance UNKNOWN" in human
    assert cli.main(["score"]) == 0
    assert "coverage 10%" in capsys.readouterr().out


def test_scope_contract_and_eligibility(run):
    write("scope.json", {"tool": 4})
    write("admissions.json", {"repositories": {"ada/tool": {"profile": "software"}}})
    result = run("audit", "ada", "--scope", "scope.json", "--admissions", "admissions.json", exit_code=4)
    assert result["repositories"][0]["status"] == "FAIL"
    assert run("verify", exit_code=4)["integrity"] == "VERIFIED"
    assert run("report", exit_code=4)["release_eligibility"] == "UNKNOWN"
    contract_path = Path(__file__).resolve().parents[1] / "docs/foundation/pfgav.json"
    contract = json.loads(contract_path.read_text(encoding="utf-8"))
    contract["cost"]["max_gets"] = 2
    write("contract.json", contract)
    result = run("audit", "ada/tool", "--contract", "contract.json", exit_code=4)
    assert result["pgi"]["coverage"] == 20 and result["budget"] == 2
    run("audit", "ada/tool", "--contract", "contract.json", "--budget", "3", exit_code=2)
    run("audit", "ada/tool", "--scope", "scope.json", exit_code=2)
    contract["versioning"]["scheme"] = "bad"
    write("contract.json", contract)
    run("audit", "ada/tool", "--contract", "contract.json", exit_code=2)


def test_invalid_inputs_and_partial_exit(run):
    result = run("audit", "ada/tool", "--budget", "1", exit_code=1)
    assert result["status"] == "PARTIAL"
    assert run("score", exit_code=1)["score"] == 0
    assert run("audit", "ada/denied", exit_code=3)["status"] == "RESTRICTED"
    assert run("verify", exit_code=3)["integrity"] == "VERIFIED"
    run("audit", "ada/../secrets", exit_code=2)
    run("audit", "ada", "--budget", "-1", exit_code=2)
    run("audit", "ada", "--config", "local.json", exit_code=2)
    write("config.json", {"owner": "ada", "repositories": {"tool": 4}, "budget": 1})
    run("audit", "--config", "config.json", "--budget", "2", exit_code=2)
    run("audit", "ada", "--output", "config.json", exit_code=2)
    Path("conflict.json").write_text('{"tool":1,"tool":4}')
    run("audit", "ada", "--scope", "conflict.json", exit_code=2)
    write(cli.SNAPSHOT, {"status": "PASS", "secret": "do not print"})
    assert "do not print" not in str(run("verify", exit_code=2))
