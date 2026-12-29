# SPDX-License-Identifier: AGPL-3.0-only
"""Durable intent before mutations. Reconstruct progress from the host on every resume."""
from contextlib import contextmanager, closing
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import time

from pfgav.praxis import canonical, digest, require, validate
from .github import GitHub, Interrupted

NAMESPACE = "pfgav-praxis-v1"


def authorize(plan, trust, operation=None):
    """The executor never provisions signers or writes to the trust directory."""
    validate(plan)
    now = int(time.time())
    require(plan["observed"] <= now < plan["expires"], "EXPIRED")
    policy = json.loads((trust / "policy.json").read_bytes())
    require(type(policy["version"]) is int and policy["version"] == 1 and isinstance(policy["revoked"], list)
            and plan["id"] not in policy["revoked"] and plan["authority"] not in policy["revoked"], "REVOKED")
    rule = policy["allow"].get(plan["id"])
    require(rule == {k: plan[k] for k in ("repository", "owner_id", "repository_id", "authority", "recipe",
                                        "scope", "operations", "base", "evidence", "checks")}, "DENIED")
    require(operation is None or operation in plan["operations"], "OUT_OF_SCOPE")
    proc = subprocess.run(["ssh-keygen", "-Y", "verify", "-f", str(trust / "allowed_signers"),
                           "-I", plan["authority"], "-n", NAMESPACE, "-s", str(trust / (plan["id"] + ".sig"))],
                          input=canonical(plan), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
    require(proc.returncode == 0, "BAD_SIGNATURE")
    require(plan["observed"] <= time.time() < plan["expires"], "EXPIRED")


@contextmanager
def lease(state, repository_id):
    """Kernel lock releases on process death. All writers for an installation share one state root."""
    with (state / f"{repository_id}.lease").open("a+b") as lock:
        lock.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise ValueError("LEASE_BUSY") from exc
        yield


class Journal:
    def __init__(self, db, plan):
        self.db, self.plan = db, plan
        self.task = digest([plan["repository_id"], plan["ref"], plan["base"], plan["scope"]])
        db.execute("CREATE TABLE IF NOT EXISTS events(task TEXT, plan TEXT, record TEXT)")
        self.records = []
        for pid, raw in db.execute("SELECT plan, record FROM events WHERE task=? ORDER BY rowid", (self.task,)):
            require(pid == plan["id"], "DUPLICATE_TASK")
            record = json.loads(raw)
            require(record["previous"] == self.previous(), "JOURNAL_DRIFT")
            self.records.append(record)

    def previous(self):
        return digest(self.records[-1]) if self.records else None

    def add(self, event, **detail):
        record = dict(event=event, at=int(time.time()), previous=self.previous(), **detail)
        with self.db:
            self.db.execute("INSERT INTO events VALUES(?,?,?)",
                            (self.task, self.plan["id"], canonical(record).decode()))
        self.records.append(record)

    def seen(self, event):
        return any(r["event"] == event for r in self.records)

    def report(self):
        return dict(plan=self.plan, events=self.records, state=self.records[-1]["event"] if self.records else "READY")


class Transaction:
    def __init__(self, plan, trust, journal, host):
        self.plan, self.trust, self.log, self.host = plan, trust, journal, host

    def mutate(self, operation, base, branch, expected, fn, *args, inverse=False):
        name = ("inverse-" if inverse else "") + operation
        # If a response was lost, only a successful read-back can advance this step.
        require(not self.log.seen("intent-" + name), "UNCERTAIN_WRITE")
        if inverse:
            authorize(self.plan, self.trust, "revert")
        require(self.host.main() == base, "BASE_DRIFT")
        require(self.host.branch(branch) == expected, "REF_DRIFT")
        if self.plan["recipe"] == "release-link":
            require(self.host.get("/releases/latest")["tag_name"] == self.plan["change"]["new"],
                    "RELEASE_DRIFT")
        authorize(self.plan, self.trust, operation)
        self.log.add("intent-" + name, base=base, expected=expected, branch=branch)
        fn(*args)

    def advance(self, before, after, inverse=False, withdraw=False, inspect=False):
        p, host, log = self.plan, self.host, self.log
        branch = "praxis/" + log.task[:24] + ("-undo" if inverse else "")
        base = next(r["sha"] for r in log.records if r["event"] == "MERGED") if inverse else p["base"]
        content, expected = (before, p["evidence"]["before"]) if inverse else (after, p["evidence"]["after"])
        prefix = "inverse-" if inverse else ""
        if not inverse and log.seen("REVERTING"):
            return self.advance(before, after, inverse=True, inspect=inspect)
        pr = host.pull(branch)
        if pr and pr["merged"]:
            require(log.seen("intent-" + prefix + "merge"), "EXTERNAL_MERGE")
            sha = pr["sha"]
            host.delta(sha, base, expected)
            require(host.main() == sha, "POST_MERGE_DRIFT")
            if not inverse and not log.seen("MERGED"):
                log.add("MERGED", sha=sha, number=pr["number"])
            ci = host.checks(sha)
            if not inverse and (withdraw or ci == "FAILED"):
                require(not inspect, "ROLLBACK_NEEDED")
                if not log.seen("REVERTING"):
                    log.add("REVERTING")
                return self.advance(before, after, inverse=True)
            require(ci != "FAILED", "ROLLBACK_FAILED")
            if ci == "WAIT":
                return "WAIT_POST_CI"
            if host.main() != sha:
                raise ValueError("POST_MERGE_DRIFT")
            return "ROLLED_BACK" if inverse else "VERIFIED"
        require(host.main() == base, "BASE_DRIFT")
        head = host.branch(branch)
        if head is None:
            require(not (pr or withdraw or inspect), "NO_BRANCH")
            self.mutate("branch", base, branch, None, host.create, branch, base, inverse=inverse)
            head = host.branch(branch)
        require(head and log.seen("intent-" + prefix + "branch"), "REF_CONFLICT")
        if head == base:
            require(not (pr or withdraw or inspect), "NO_COMMIT")
            self.mutate("commit", base, branch, base, host.commit, branch, base, content, inverse, inverse=inverse)
            head = host.branch(branch)
        require(head and head != base and log.seen("intent-" + prefix + "commit"), "REF_CONFLICT")
        host.delta(head, base, expected)
        if not pr:
            require(not (withdraw or inspect), "NO_PR")
            self.mutate("pull", base, branch, head, host.open, branch, inverse, inverse=inverse)
            pr = host.pull(branch)
        require(pr and log.seen("intent-" + prefix + "pull") and pr["head"] == head
                and pr["base"] == base, "PR_DRIFT")
        if not log.seen(prefix + "PR"):
            log.add(prefix + "PR", number=pr["number"], sha=head)
        if pr["state"] == "closed":
            require(not inverse and log.seen("intent-withdraw"), "PR_CLOSED")
            return "WITHDRAWN"
        ci = host.checks(head)
        if withdraw or ci == "FAILED":
            require(not inverse and not inspect, "ROLLBACK_BLOCKED")
            self.mutate("withdraw", base, branch, head, host.withdraw, pr["number"])
            closed = host.pull(branch)
            require(closed and not closed["merged"] and closed["head"] == head
                    and closed["state"] == "closed" and host.main() == base, "WITHDRAW_FAILED")
            return "WITHDRAWN"
        if ci == "WAIT" or not pr["clean"]:
            return "WAIT_CI"
        if inspect or "merge" not in p["operations"]:
            return "REVIEW_READY"
        require(host.pull(branch) == pr, "PR_DRIFT")
        self.mutate("merge", base, branch, head, host.merge, pr["number"], head, inverse=inverse)
        merged = host.pull(branch)
        require(merged and merged["merged"] and merged["head"] == head, "MERGE_UNCONFIRMED")
        return self.advance(before, after, inverse=inverse)


def run(plan, state: Path, trust: Path, action="status", *, transport=GitHub):
    validate(plan)
    require(action in ("status", "authorize", "execute", "verify", "rollback"), "COMMAND")
    require(state.resolve(strict=True) != trust.resolve(strict=True)
            and not state.resolve().is_relative_to(trust.resolve())
            and not trust.resolve().is_relative_to(state.resolve()), "STATE_SCOPE")
    if action == "authorize":
        authorize(plan, trust)
        return dict(state="AUTHORIZED", id=plan["id"], expires=plan["expires"])
    rid = plan["repository_id"]
    with lease(state, rid), closing(sqlite3.connect(state / f"{rid}.sqlite", timeout=0)) as db:
        log = Journal(db, plan)
        if action == "status":
            return log.report()
        authorize(plan, trust)
        if action == "execute" and (log.seen("WITHDRAWN") or log.seen("ROLLED_BACK")
                                    or log.seen("VERIFIED") and not log.seen("REVERTING")):
            return log.report()
        if action == "rollback" and (log.seen("WITHDRAWN") or log.seen("ROLLED_BACK")):
            return log.report()
        host = transport(plan)
        tx = Transaction(plan, trust, log, host)
        try:
            before, after = host.inputs()
            outcome = tx.advance(before, after, withdraw=action == "rollback", inspect=action == "verify")
        except Interrupted as exc:
            log.add("PAUSED", reason=str(exc), requests=host.calls)
        except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError) as exc:
            reason = str(exc) if isinstance(exc, ValueError) and str(exc).replace("_", "").isupper() else "INVALID_EVIDENCE"
            log.add("STOPPED", reason=reason, requests=host.calls)
        else:
            log.add(outcome, requests=host.calls)
        return log.report()
