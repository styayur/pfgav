# SPDX-License-Identifier: AGPL-3.0-only
"""Faults use a disposable bare repository. No live credentials, no public writes."""
import json
from pathlib import Path
import subprocess
import time

import pytest

from pfgav import cli
from pfgav.praxis import benchmark, canonical, digest, patch, proposal, require, validate
from praxis import engine
from praxis.github import Interrupted


def finding():
    return dict(repository="example/demo", repository_id=7, owner_id=8, base="1" * 40, recipe="security-link",
                path="README.md", text="# Demo\n", source="Report privately", observed=int(time.time()),
                authority="operator", checks=["verify"], merge=True)


def sign(home, plan):
    key = home / "temporary"
    if not key.exists():
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-f", str(key), "-N", ""], check=True)
    (home / "allowed_signers").write_bytes(b"operator " + (home / "temporary.pub").read_bytes())
    (home / "policy.json").write_bytes(canonical(dict(version=1, revoked=[], allow={plan["id"]: {
        k: plan[k] for k in "repository owner_id repository_id authority recipe scope operations base evidence checks".split()}})))
    f = home / plan["id"]
    f.write_bytes(canonical(plan))
    subprocess.run(["ssh-keygen", "-Y", "sign", "-f", str(key), "-n", engine.NAMESPACE, str(f)], check=True)


class Lab:
    calls = 0
    fault = None

    def __init__(self, root):
        self.repo = root / "isolation.git"
        subprocess.run(["git", "init", "--bare", "-q", "--initial-branch=main", str(self.repo)], check=True)
        self.prs, self.writes = {}, []
        self.base = self.build(finding()["text"])
        self.git("update-ref", "refs/heads/main", self.base)
        self.plan = proposal(**dict(finding(), base=self.base))

    def git(self, *args, data=b""):
        return subprocess.check_output(["git", "-C", str(self.repo), "-c", "core.hooksPath=disabled",
            "-c", "user.name=Lab", "-c", "user.email=lab@example.invalid", *args], input=data).decode().strip()

    def build(self, content, *parent):
        blob = self.git("hash-object", "-w", "--stdin", data=content.encode())
        tree = self.git("mktree", data=f"100644 blob {blob}\tREADME.md\n".encode())
        return self.git("commit-tree", tree, *parent, "-m", "isolated")

    def main(self):
        return self.git("rev-parse", "main")

    def branch(self, name):
        return self.git("for-each-ref", "--format=%(objectname)", "refs/heads/" + name) or None

    def create(self, name, base):
        self.git("update-ref", "refs/heads/" + name, base, "0" * 40)
        self.writes.append("branch")
        if self.fault == "network":
            raise Interrupted("TRANSPORT")

    def inputs(self):
        original = finding()["text"]
        return original, patch("security-link", "README.md", original, "Report privately", {})

    def commit(self, name, base, content, inverse):
        self.git("update-ref", "refs/heads/" + name, self.build(content, "-p", base), base)
        self.writes.append("commit")
        if self.fault == "partial":
            raise Interrupted("TRANSPORT")

    def delta(self, sha, base, expected):
        require(self.git("rev-parse", sha + "^") == base, "PARENT")
        require(digest(self.git("show", sha + ":README.md") + "\n") == expected, "READBACK")

    def open(self, name, inverse):
        self.writes.append("pr")
        self.prs[name] = dict(number=len(self.prs) + 1, merged=False, head=self.branch(name),
                              state="open", base=self.main(), clean=True)

    def pull(self, name):
        if self.fault == "limit":
            raise Interrupted("RATE_LIMIT")
        return self.prs.get(name)

    def checks(self, sha):
        if self.fault in ("ci", "rollback") or self.fault == "post" and sha == self.main() and len(self.prs) == 1:
            return "FAILED"
        return "WAIT" if self.fault == "pending" else "PASS"

    def withdraw(self, number):
        if self.fault != "rollback":
            list(self.prs.values())[number - 1]["state"] = "closed"

    def merge(self, number, head):
        pr = list(self.prs.values())[number - 1]
        self.git("update-ref", "refs/heads/main", head, pr["base"])
        pr.update(merged=True, sha=head, state="closed")
        self.writes.append("merge")


@pytest.fixture
def lab(tmp_path):
    target = Lab(tmp_path)
    state, trust = tmp_path / "state", tmp_path / "trust"
    state.mkdir()
    trust.mkdir()
    sign(trust, target.plan)
    target.state, target.trust = state, trust
    target.run = lambda action="execute": engine.run(target.plan, state, trust, action, transport=lambda _: target)
    return target


def test_normal_resume_and_undo(lab):
    assert lab.run("authorize")["state"] == "AUTHORIZED"
    assert lab.run()["state"] == lab.run()["state"] == lab.run("verify")["state"] == "VERIFIED"
    assert lab.writes == ["branch", "commit", "pr", "merge"]
    assert lab.run("rollback")["state"] == lab.run("verify")["state"] == "ROLLED_BACK"
    assert lab.git("diff", lab.base, "main") == "" and lab.main() != lab.base


@pytest.mark.parametrize("fault", ["network", "limit", "partial", "pending"])
def test_recover(lab, fault):
    lab.fault = fault
    assert lab.run()["state"] == ("WAIT_CI" if fault == "pending" else "PAUSED")
    lab.fault = None
    assert lab.run()["state"] == "VERIFIED"
    assert lab.writes == ["branch", "commit", "pr", "merge"]


@pytest.mark.parametrize("fault,expected", [("post", "ROLLED_BACK"), ("ci", "WITHDRAWN"), ("rollback", "STOPPED")])
def test_failed_verification(lab, fault, expected):
    lab.fault = fault
    assert lab.run()["state"] == expected
    assert not lab.git("diff", lab.base, "main")


def test_conflict_and_drift(lab):
    with engine.lease(lab.state, 7), pytest.raises(ValueError, match="LEASE_BUSY"):
        lab.run()
    lab.git("update-ref", "refs/heads/main", lab.build("other\n"))
    assert lab.run()["events"][-1]["reason"] == "BASE_DRIFT" and not lab.writes


def test_denied(lab, monkeypatch):
    policy = lab.trust / "policy.json"
    data = json.loads(policy.read_bytes())
    policy.write_bytes(canonical(dict(data, revoked=[lab.plan["id"]])))
    with pytest.raises(ValueError, match="REVOKED"):
        lab.run()
    policy.write_bytes(canonical(data))
    (lab.trust / (lab.plan["id"] + ".sig")).write_bytes(b"invalid")
    with pytest.raises(ValueError, match="BAD_SIGNATURE"):
        lab.run()
    with pytest.raises(ValueError):
        validate(dict(lab.plan, risk="HIGH"))
    monkeypatch.setattr(time, "time", lambda: lab.plan["expires"])
    with pytest.raises(ValueError, match="EXPIRED"):
        lab.run()
    assert not lab.writes


def test_cli_api_and_populations(tmp_path):
    source, out = tmp_path / "finding", tmp_path / "plan"
    source.write_bytes(canonical(finding()))
    assert cli.main(["remedy", str(source), "--output", str(out)]) == 0
    assert cli.main(["preview", str(out), "--json"]) == 0
    assert cli.main(["remedy", str(source), "--output", str(out)]) == 2
    assert benchmark([], "field")["verified"]["ratio"] is None
    with pytest.raises(ValueError):
        benchmark([{"population": "isolated"}], "field")


def test_recipes():
    wf = ".github/workflows/test.yml"
    old, new = "actions/example@" + "1" * 40, "actions/example@" + "2" * 40
    assert patch("action-pin", wf, "  - uses: " + old, "2" * 40, dict(old=old, new=new)).endswith(new)
    assert patch("ci-path", wf, "  cache-dependency-path: uv.lock", "lock",
                 dict(old="uv.lock", new="api/uv.lock")).endswith("api/uv.lock")
    assert patch("release-link", "README.md", "/releases/tag/v0.1.0)", "v0.4.0",
                 dict(old="v0.1.0", new="v0.4.0")).endswith("v0.4.0)")
    for name in ("baseline", "evidence"):
        target = f"evidence/{name}.json"
        first = patch(name, target, "[]", "source", {})
        assert json.loads(first)[0]["sha256"] == digest("source")
        with pytest.raises(ValueError):
            patch(name, target, first, "source", {})
    for path in ("LICENSE", ".github/CODEOWNERS", "policy.json", "../README.md"):
        with pytest.raises(ValueError):
            patch("security-link", path, "a", "b", {})


def test_task_scope_and_revocation_between_writes(lab):
    raw = lab.trust / "policy.json"
    original = lab.create

    def stop_after_create(*args):
        original(*args)
        raw.write_bytes(canonical(dict(json.loads(raw.read_bytes()), revoked=[lab.plan["authority"]])))

    lab.create = stop_after_create
    assert lab.run()["events"][-1]["reason"] == "REVOKED"
    assert lab.writes == ["branch"]
    lab.plan = proposal(**dict(finding(), base=lab.base, merge=False))
    with pytest.raises(ValueError, match="DUPLICATE_TASK"):
        lab.run()


def test_schema_and_recomputed_tampering():
    import jsonschema
    finding_data = finding()
    plan = proposal(**finding_data)
    for name, data in (("finding", finding_data), ("remediation", plan)):
        schema = Path(__file__).parents[1] / "pfgav" / "schemas" / (name + ".schema.json")
        jsonschema.validate(data, json.loads(schema.read_bytes()))
    with pytest.raises(ValueError):
        proposal(**dict(finding_data, merge="no"))
    altered = dict(plan, scope=["evidence/baseline.json"])
    del altered["id"]
    altered["id"] = digest(altered)
    with pytest.raises(ValueError):
        validate(altered)


def test_cleanup_cas_in_disposable_peer(lab, tmp_path, monkeypatch):
    from praxis import cleanup
    branch = "praxis/" + "0" * 24
    remote = tmp_path / "peer.git"
    subprocess.run(["git", "init", "--bare", "-q", str(remote)], check=True)
    lab.git("update-ref", "refs/recovery/head", lab.base)
    # Substitute a local-only wire for the isolated exercise.
    monkeypatch.setattr(cleanup, "git", lambda _mirror, *args: subprocess.check_output(
        ["git", "-C", str(lab.repo), *args], stderr=subprocess.DEVNULL, env=dict(
            __import__("os").environ, GIT_ALLOW_PROTOCOL="file")))
    cleanup.transfer(lab.repo, str(remote), branch, lab.base, True)
    with pytest.raises(subprocess.CalledProcessError):
        cleanup.transfer(lab.repo, str(remote), branch, "a" * 40, False)
    assert lab.git("ls-remote", str(remote), branch).startswith(lab.base)
    cleanup.transfer(lab.repo, str(remote), branch, lab.base, False)
    assert lab.git("ls-remote", str(remote), branch) == ""
    cleanup.transfer(lab.repo, str(remote), branch, lab.base, True)
    assert lab.git("ls-remote", str(remote), branch).startswith(lab.base)


def test_host_checks_bind_app_sha_and_coverage():
    from praxis.github import GitHub
    host = GitHub(proposal(**finding()))
    head = "2" * 40
    job = dict(name="verify", status="completed", head_sha=head, conclusion="success", app=dict(id=1))
    host.get = lambda path: dict(check_runs=[job], total_count=1)
    assert host.checks(head) == "WAIT"
    job["app"]["id"] = 15368
    assert host.checks(head) == "PASS"
    job["conclusion"] = "skipped"
    assert host.checks(head) == "FAILED"
    with pytest.raises(ValueError, match="CI_SCOPE"):
        host.checks("3" * 40)
