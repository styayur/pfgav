# SPDX-License-Identifier: AGPL-3.0-only
"""Narrow lifecycle for a verified Praxis PR branch. Separate approval and recovery mirror."""
import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import time

from pfgav.praxis import canonical, digest, require, validate
from .engine import Journal, authorize, lease
from .github import GitHub


def transfer(mirror, remote, branch, head, restore):
    """Git sends its advertised old ID in the receive-pack transaction. Reject stale advertisements."""
    hooks = mirror / "praxis-hooks"
    hooks.mkdir(exist_ok=True)
    hook = hooks / "pre-push"
    ref = "refs/heads/" + branch
    zero = "0" * 40
    old, new = (zero, head) if restore else (head, zero)
    # All variables below are literal hex IDs and internally generated ref names.
    hook.write_text(f"""#!/bin/sh
set -eu
read -r src new dst old
test "$dst" = "{ref}"
test "$new" = "{new}"
test "$old" = "{old}"
if read -r extra; then exit 1; fi
""", encoding="ascii", newline="\n")
    hook.chmod(0o700)
    git(mirror, "-c", "core.hooksPath=" + str(hooks), "push", "--porcelain", remote,
        ("refs/recovery/head" if restore else "") + ":" + ref)


def git(mirror, *args):
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT="0",
               GIT_ALLOW_PROTOCOL="https")
    return subprocess.check_output(["git", "-C", str(mirror), "-c", "http.followRedirects=false",
                                    "-c", "credential.helper=!gh auth git-credential", *args],
                                   env=env, stderr=subprocess.DEVNULL, timeout=90).decode().strip()


def cleanup(plan, state, trust, action):
    """Only one unprotected, non-default, freshly created branch whose entire tree was integrated."""
    validate(plan)
    require(action in ("preview", "retire", "restore") and not state.resolve().is_relative_to(trust.resolve())
            and not trust.resolve().is_relative_to(state.resolve()), "SCOPE")
    rid = plan["repository_id"]
    with lease(state, rid), closing(sqlite3.connect(state / f"{rid}.sqlite", timeout=0)) as db:
        log = Journal(db, plan)
        require(log.seen("VERIFIED") and not log.seen("REVERTING"), "UNVERIFIED")
        branch = "praxis/" + log.task[:24]
        host = GitHub(plan)
        pr = host.pull(branch)
        require(pr and pr["merged"] and pr["state"] == "closed" and pr["sha"] == host.main(), "STALE")
        head = pr["head"]
        require(any(r["event"] == "PR" and r["sha"] == head and r["number"] == pr["number"]
                    for r in log.records), "HEAD")
        for sha in (head, pr["sha"]):
            host.delta(sha, plan["base"], plan["evidence"]["after"])
        trees = [host.get("/git/commits/" + sha)["tree"]["sha"] for sha in (head, pr["sha"])]
        require(trees[0] == trees[1] and host.checks(pr["sha"]) == "PASS", "NOT_INTEGRATED")
        receipt = dict(plan=plan["id"], branch=branch, head=head, merge=pr["sha"], tree=trees[0],
                       operations=["retire", "restore"], expires=plan["expires"])
        if action == "preview":
            return receipt
        restore = action == "restore"
        require(not log.seen("intent-" + action) and (not restore or log.seen("RETIRED")), "DUPLICATE")
        authorize(plan, trust)
        policy = json.loads((trust / "policy.json").read_bytes())
        require(digest(receipt) in policy.get("cleanup", []) and digest(receipt) not in policy["revoked"], "DENIED")
        mirror = state / (log.task + ".git")
        remote = "https://github.com/" + plan["repository"] + ".git"
        if not restore:
            info = host.get("/branches/" + branch)
            require(not info["protected"] and info["commit"]["sha"] == head and
                    not host.get("/pulls?state=open&base=" + branch), "IN_USE")
            mirror.mkdir(exist_ok=True)
            git(mirror, "init", "--bare", "--quiet")
            git(mirror, "fetch", "--no-tags", remote, "refs/heads/" + branch + ":refs/recovery/head")
        require(git(mirror, "rev-parse", "refs/recovery/head") == head, "BACKUP")
        git(mirror, "fsck", "--full", "--no-dangling")
        require(host.branch(branch) == (None if restore else head) and host.main() == pr["sha"], "DRIFT")
        authorize(plan, trust)
        policy = json.loads((trust / "policy.json").read_bytes())
        require(digest(receipt) in policy.get("cleanup", []) and digest(receipt) not in policy["revoked"], "DENIED")
        subprocess.run(["ssh-keygen", "-Y", "verify", "-f", str(trust / "allowed_signers"),
                        "-I", plan["authority"], "-n", "pfgav-cleanup-v1",
                        "-s", str(trust / (digest(receipt) + ".sig"))], input=canonical(receipt),
                       check=True, timeout=10)
        require(time.time() < receipt["expires"], "EXPIRED")
        log.add("intent-" + action, branch=branch, sha=head)
        transfer(mirror, remote, branch, head, restore)
        require(host.branch(branch) == (head if restore else None) and host.main() == pr["sha"], "STOP_VERIFY")
        log.add("RESTORED" if restore else "RETIRED", sha=head, requests=host.calls)
        return log.report()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["preview", "retire", "restore"])
    for name in ("plan", "state", "trust"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    print(canonical(cleanup(json.loads(args.plan.read_bytes()), args.state, args.trust, args.action)).decode(), end="")
