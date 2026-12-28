# SPDX-License-Identifier: AGPL-3.0-only
"""Offline rehearsal with real bare Git refs and disposable OpenSSH keys."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess

import pytest

from scripts import authorized_repair as repair


NAME = "matsh"
README = b"# Local example\n"


class Operator:
    def __init__(self, home):
        self.home = home
        self.clone = home / (NAME + ".git")
        self.clone.mkdir()
        self.git("init", "--bare", "--quiet", "--object-format=sha1", "--initial-branch=main")
        self.git("remote", "add", "origin", "https://github.com/styayur/matsh.git")
        self.blobs = []
        entries = []
        for filename, data in [("README.md", README), ("SECURITY.md", b"# Security\n"),
                               ("other.txt", b"Keep me\n")]:
            oid = self.git("hash-object", "-w", "--stdin", data=data).decode()
            self.blobs.append(oid)
            entries.append(f"100644 blob {oid}\t{filename}\n")
        tree = self.git("mktree", data="".join(entries).encode()).decode()
        self.base = self.git("-c", "user.name=Local", "-c", "user.email=test@example.invalid",
                             "commit-tree", tree, "-m", "Fixture").decode()
        self.git("update-ref", "refs/heads/main", self.base)
        self.meta = dict(id=1512384641, full_name="styayur/matsh", owner=dict(id=324560549, login="styayur"),
                         private=False, visibility="public", fork=False, archived=False, disabled=False,
                         mirror_url=None, default_branch="main")
        self.branch = dict(name="main", commit=dict(sha=self.base), protected=True)

    def git(self, *args, data=b""):
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
        env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_ALLOW_PROTOCOL="")
        return subprocess.check_output(["git", "-c", "core.hooksPath=" + os.devnull, *args],
                                       input=data, cwd=self.clone, env=env, timeout=15).strip()

    def read(self, path):
        return {"/repos/styayur/matsh": self.meta, "/repos/styayur/matsh/branches/main": self.branch}[path]

    def run(self, execute=None, rollback=None):
        return repair.run(self.home, NAME, execute, rollback, self.read)

    def log(self):
        return [json.loads(line) for line in (self.home / "repairs.jsonl").read_bytes().splitlines()]

    def sign(self, request, *, namespace=repair.NAMESPACE):
        key = self.home / "ephemeral"
        if not key.exists():
            subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(key)],
                           check=True, timeout=15)
            public = Path(str(key) + ".pub").read_bytes().split()[:2]
            (self.home / "allowed_signers").write_bytes(b"styayur " + b" ".join(public) + b"\n")
        nonce = request["request"]
        filename = self.home / (nonce + ".json")
        filename.write_bytes(repair.encode(request))
        subprocess.run(["ssh-keygen", "-Y", "sign", "-f", str(key), "-n", namespace, str(filename)],
                       check=True, timeout=15)
        return nonce


@pytest.fixture
def operator(tmp_path, monkeypatch):
    op = Operator(tmp_path)
    monkeypatch.setitem(repair.RECIPES, NAME, tuple(op.blobs[:2]))
    return op


def test_signed_local_proposal_and_separate_rollback(operator):
    op = operator
    before = op.git("count-objects", "-v")
    request = op.run()
    assert op.git("count-objects", "-v") == before
    assert not op.git("for-each-ref", repair.REF)
    assert request["sha256"] == sha256(README + b"\n" + repair.LINE + b"\n").hexdigest()
    nonce = op.sign(request)
    assert op.run(nonce)["state"] == "VERIFIED"
    assert op.git("rev-parse", repair.REF + "^").decode() == op.base
    assert op.git("show", repair.REF + ":README.md") == README + b"\n" + repair.LINE
    assert op.git("show", "main:README.md") == README.strip()
    assert op.git("diff", "--name-only", "main", repair.REF) == b"README.md"
    undo = op.run(rollback=nonce)
    assert undo["candidate"] == request["candidate"]
    with pytest.raises(repair.Denied, match="GRANT_MISMATCH"):
        op.run(nonce, nonce)
    assert op.run(op.sign(undo), nonce)["state"] == "ROLLED_BACK"
    assert not op.git("for-each-ref", repair.REF)
    assert op.git("show-ref").decode() == op.base + " refs/heads/main"
    with pytest.raises(repair.Denied, match="REPLAY"):
        op.run(nonce)  # consumed approval stays consumed after rollback
    assert not op.git("for-each-ref", repair.REF)
    states = [entry["state"] for entry in op.log()]
    assert states[:8] == ["OBSERVED", "PLANNED", "OBSERVED", "PLANNED", "AUTHORIZED",
                          "INTENT", "EXECUTED", "VERIFIED"]
    assert states.count("ROLLED_BACK") == 1 and states[-1] == "STOPPED"
    assert "ephemeral" not in str(op.log()) and str(op.home) not in str(op.log())


def test_missing_wrong_or_manipulated_approval(operator):
    op = operator
    plan = op.run()
    with pytest.raises(repair.Denied):
        op.run(plan["request"])
    with pytest.raises(repair.Denied, match="SIGNATURE_DENIED"):
        op.run(op.sign(plan, namespace="unrelated"))
    plan = op.run()
    nonce = op.sign(plan)
    (op.home / (nonce + ".json")).write_bytes(repair.encode(dict(plan, expires=plan["expires"] + 1)))
    with pytest.raises(repair.Denied, match="SIGNATURE_DENIED"):
        op.run(nonce)
    with pytest.raises(repair.Denied, match="GRANT_MISMATCH"):
        op.run(op.sign(dict(op.run(), path="LICENSE")))
    assert not op.git("for-each-ref", repair.REF) and not list(op.home.glob("*.used"))


def test_expired_and_future_approval(operator, monkeypatch):
    op = operator
    plan = op.run()
    request = op.sign(plan)
    for now in (plan["issued"] - 1, plan["expires"]):
        monkeypatch.setattr(repair.time, "time", lambda: now)
        with pytest.raises(repair.Denied, match="OUTSIDE_WINDOW"):
            op.run(request)
    assert not op.git("for-each-ref", repair.REF)


def test_scope_and_control_drift(operator, monkeypatch):
    op = operator
    with pytest.raises(repair.Denied, match="NO_RECIPE"):
        repair.run(op.home, "OPin", read=op.read)
    for changes in (dict(id=1), dict(private=True), dict(fork=True), dict(archived=True),
                    dict(full_name="styayur/other"), dict(visibility="private"), dict(default_branch="dev")):
        with monkeypatch.context() as m:
            for key, value in changes.items():
                m.setitem(op.meta, key, value)
            with pytest.raises(repair.Denied, match="SCOPE_CHANGED"):
                op.run()
    op.branch["protected"] = False
    with pytest.raises(repair.Denied, match="BRANCH_CHANGED"):
        op.run()
    op.branch["protected"] = True
    op.branch["commit"]["sha"] = "0" * 40
    with pytest.raises(repair.Denied, match="STALE"):
        op.run()
    op.branch["commit"]["sha"] = op.base
    monkeypatch.setitem(repair.RECIPES, NAME, (op.blobs[0], "1" * 40))
    with pytest.raises(repair.Denied, match="RECIPE_DRIFT"):
        op.run()
    assert not op.git("for-each-ref", repair.REF)


def test_denied_without_operator_state_or_for_untrusted_id(operator, monkeypatch, capsys):
    monkeypatch.delenv("PFGAV_REPAIR_HOME", raising=False)
    assert repair.main([NAME]) == 1
    assert json.loads(capsys.readouterr().out)["reason"] == "PROTECTED_HOME_REQUIRED"
    with pytest.raises(repair.Denied, match="INVALID_REQUEST_ID"):
        operator.run("../../untrusted")
    assert "untrusted" not in str(operator.log())


def test_interrupted_readback_and_conflicting_ref(operator, monkeypatch):
    op = operator
    request = op.run()
    nonce = op.sign(request)
    with monkeypatch.context() as m:
        def unavailable(*args):
            raise TimeoutError("sensitive")
        m.setattr(repair, "verify", unavailable)
        with pytest.raises(repair.Denied, match="UNVERIFIED"):
            op.run(nonce)
    assert op.log()[-1]["state"] == "UNVERIFIED" and "sensitive" not in str(op.log())
    with pytest.raises(repair.Denied, match="REF_OCCUPIED"):
        op.run(nonce)
    undo = op.sign(op.run(rollback=nonce))
    op.git("update-ref", repair.REF, op.base)
    with pytest.raises(repair.Denied, match="READBACK_DRIFT"):
        op.run(undo, nonce)
    assert op.git("rev-parse", repair.REF).decode() == op.base


def test_reobserve_before_writing_and_durable_intent(operator, monkeypatch):
    op = operator
    nonce = op.sign(op.run())
    calls = 0

    def drift(path):
        nonlocal calls
        calls += 1
        return dict(op.branch, commit=dict(sha="f" * 40)) if calls == 4 else op.read(path)

    with pytest.raises(repair.Denied, match="STALE"):
        repair.run(op.home, NAME, nonce, read=drift)
    before = op.git("count-objects", "-v")
    record = repair.record

    def full_disk(path, *args):
        if path.suffix == ".used":
            raise OSError("full")
        record(path, *args)

    monkeypatch.setattr(repair, "record", full_disk)
    with pytest.raises(repair.Denied, match="UNVERIFIED"):
        op.run(nonce)
    assert before == op.git("count-objects", "-v")
    assert not op.git("for-each-ref", repair.REF)
