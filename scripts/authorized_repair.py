# SPDX-License-Identifier: AGPL-3.0-only
"""Prepare or retract one local README proposal. Run only from a trusted checkout."""
import argparse
from hashlib import sha256
from http.client import HTTPSConnection, HTTPException
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]
NAMESPACE = "pfgav-local-repair-v1"
REF = "refs/pfgav/security-link"
LINE = b"See the [security policy](SECURITY.md) for private reporting instructions."
# Explicitly reviewed input blobs. Observation alone never admits a write target.
RECIPES = {
    "matsh": ("5760a3a1b79c2ecbde11726fbe20419b9e5557dc", "7d8fa117bfc6614f93a305fa6aac3ba952eb61b8"),
    "Entomarium": ("ab2f18df13e7bfc15a4c8327605b719b709a97db", "b6ce788e98cbdf71cc67448ada9bc4fb56529894"),
}


class Denied(Exception):
    """Only constant reason codes are eligible for the operator journal."""


def require(ok, reason):
    if not ok:
        raise Denied(reason)


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def record(path, data, mode="xb"):
    with path.open(mode) as stream:
        stream.write(encode(data))
        stream.flush()
        os.fsync(stream.fileno())


def read_public(path):
    conn = HTTPSConnection("api.github.com", timeout=15)
    try:
        conn.request("GET", path, headers={"User-Agent": NAMESPACE})
        response = conn.getresponse()
        require(response.status == 200, "PUBLIC_READ_FAILED")
        return json.loads(response.read(1_000_000))
    finally:
        conn.close()


def observe(name, read):
    scope = json.loads((ROOT / "policy/observation-scope.json").read_bytes())
    require(name in RECIPES and name in scope, "NO_RECIPE")
    repo = "styayur/" + name
    path = "/repos/" + repo
    meta = read(path)
    require(meta["id"] == scope[name] and meta["full_name"] == repo
            and meta["owner"]["id"] == 324560549 and meta["owner"]["login"] == "styayur"
            and meta["private"] is False and meta["visibility"] == "public"
            and meta["fork"] is False and meta["archived"] is False and meta["disabled"] is False
            and meta["mirror_url"] is None and meta["default_branch"] == "main", "SCOPE_CHANGED")
    branch = read(path + "/branches/main")
    base = branch["commit"]["sha"]
    require(branch["protected"] is True and branch["name"] == "main"
            and re.fullmatch("[0-9a-f]{40}", base), "BRANCH_CHANGED")
    return dict(repository=repo, repository_id=scope[name], base=base)


def local(home, name, subject):
    """Only a separate bare clone. No checkout, hooks, lazy fetch, replacement or credentials."""
    directory = home / (name + ".git")
    require(directory.resolve(strict=True) == directory, "CLONE_REDIRECT")
    env = {k: v for k, v in os.environ.items()
           if k.upper() in {"PATH", "SYSTEMROOT", "WINDIR", "PATHEXT", "TEMP", "TMP", "TMPDIR"}}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_ALLOW_PROTOCOL="",
               GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")

    def git(*args, data=b""):
        return subprocess.check_output(
            ["git", "-c", "core.hooksPath=" + os.devnull, *args], cwd=directory, env=env,
            input=data, stderr=subprocess.DEVNULL, timeout=15)

    require(git("rev-parse", "--is-bare-repository").strip() == b"true"
            and Path(git("rev-parse", "--absolute-git-dir").decode().strip()).resolve() == directory
            and git("remote").strip() == b"origin"
            and git("remote", "get-url", "--all", "origin").decode().strip()
            == "https://github.com/" + subject["repository"] + ".git", "WRONG_CLONE")
    require(git("rev-parse", "refs/heads/main").decode().strip() == subject["base"], "STALE")
    return git


def proposal(git, name, base, nonce, issued, *, write=False):
    """Compute the exact three Git objects. Only the authorized execution writes them."""
    readme, policy = RECIPES[name]
    files = git("ls-tree", base, "README.md", "SECURITY.md")
    require(files == (f"100644 blob {readme}\tREADME.md\n"
                      f"100644 blob {policy}\tSECURITY.md\n").encode(), "RECIPE_DRIFT")
    raw = git("cat-file", "blob", readme)
    for oid, data in [(readme, raw), (policy, git("cat-file", "blob", policy))]:
        require(git("hash-object", "--stdin", data=data).decode().strip() == oid, "BAD_BLOB")
    require(b"security.md" not in raw.lower() and raw.endswith(b"\n"), "INPUT_CHANGED")
    target = raw + b"\n" + LINE + b"\n"

    def store(kind, data):
        flags = ["-w"] if write else []
        return git("hash-object", "-t", kind, *flags, "--stdin", data=data).decode().strip()

    blob = store("blob", target)
    tree = git("cat-file", "tree", base + "^{tree}")
    entry = b"100644 README.md\0"
    source = entry + bytes.fromhex(readme)
    require(tree.count(source) == 1, "AMBIGUOUS_TREE")
    changed = store("tree", tree.replace(source, entry + bytes.fromhex(blob)))
    identity = f"PFGAV local proposal <review@example.invalid> {issued} +0000"
    commit = (f"tree {changed}\nparent {base}\nauthor {identity}\ncommitter {identity}\n\n"
              f"Link to the security policy\n\nPFGAV request {nonce}\n").encode()
    return dict(candidate=store("commit", commit), path="README.md", before=readme,
                policy=policy, after=blob, sha256=sha256(target).hexdigest(), append=LINE.decode())


def verify(git, plan):
    base, candidate = plan["base"], plan["candidate"]
    require(git("for-each-ref", "--format=%(refname) %(objectname) %(symref)", REF)
            == f"{REF} {candidate} \n".encode()
            and git("rev-parse", "refs/heads/main").decode().strip() == base
            and git("diff-tree", "--no-commit-id", "--name-only", "-r", base, candidate)
            == b"README.md\n"
            and sha256(git("cat-file", "blob", candidate + ":README.md")).hexdigest()
            == plan["sha256"], "READBACK_DRIFT")


def signed(home, nonce):
    path = home / (nonce + ".json")
    signers = home / "allowed_signers"
    require(signers.resolve(strict=True) == signers and signers.is_file(), "UNTRUSTED_SIGNERS")
    raw = path.read_bytes()
    result = subprocess.run(
        ["ssh-keygen", "-Y", "verify", "-f", str(signers), "-I", "styayur",
         "-n", NAMESPACE, "-s", str(path) + ".sig"],
        input=raw, capture_output=True, timeout=15)
    require(result.returncode == 0, "SIGNATURE_DENIED")
    grant = json.loads(raw)
    require(encode(grant) == raw, "NONCANONICAL_GRANT")
    return grant


def valid(issued):
    require(type(issued) is int and issued <= int(time.time()) < issued + 600, "OUTSIDE_WINDOW")


def run(home, name, execute=None, rollback=None, read=read_public):
    home = home.resolve(strict=True)
    require(home.is_dir() and not home.is_relative_to(ROOT), "UNSAFE_HOME")
    journal = home / "repairs.jsonl"
    nonce = execute if execute is not None else secrets.token_hex(16)
    context = {"mode": "execute" if execute is not None else "preview",
               "action": "rollback" if rollback is not None else "prepare"}

    def log(state, **fields):
        record(journal, dict(context, state=state, at=int(time.time()), **fields), "ab")

    try:
        require(all(re.fullmatch("[0-9a-f]{32}", n) for n in (nonce, rollback) if n is not None),
                "INVALID_REQUEST_ID")
        context["request"] = nonce
        subject = observe(name, read)
        context.update(subject)
        log("OBSERVED")
        git = local(home, name, subject)
        grant = signed(home, nonce) if execute is not None else None
        issued = int(time.time()) if grant is None else grant["issued"]
        valid(issued)
        base = subject["base"]
        binding = dict(subject, version=NAMESPACE, ref=REF, workspace=sha256(os.fsencode(home)).hexdigest())
        if rollback is None:
            require(not git("for-each-ref", REF), "REF_OCCUPIED")
            change = proposal(git, name, base, nonce, issued)
        else:
            prior = json.loads((home / (rollback + ".used")).read_bytes())
            change = proposal(git, name, base, rollback, prior["issued"])
            require(prior == dict(binding, **change, request=rollback, action="prepare", rollback=None,
                                  issued=prior["issued"], expires=prior["issued"] + 600), "FOREIGN_PROPOSAL")
            verify(git, prior)
        plan = dict(binding, **change, request=nonce, action=context["action"], rollback=rollback,
                    issued=issued, expires=issued + 600)
        context.update(candidate=plan["candidate"], digest=sha256(encode(plan)).hexdigest())
        log("PLANNED")
        if execute is None:
            record(home / (nonce + ".json"), plan)
            return plan
        require(encode(grant) == encode(plan), "GRANT_MISMATCH")
        require(observe(name, read) == subject, "STALE")
        valid(issued)
        log("AUTHORIZED", principal="styayur", namespace=NAMESPACE)
        # Exclusive, durable intent before any Git write. Never retry an ambiguous operation.
        try:
            record(home / (nonce + ".used"), plan)
        except FileExistsError as exc:
            raise Denied("REPLAY") from exc
        candidate = plan["candidate"]
        if rollback is None:
            require(proposal(git, name, base, nonce, issued, write=True) == change, "PLAN_DRIFT")
            action = f"create {REF} {candidate}"
        else:
            action = f"delete {REF} {candidate}"
        log("INTENT")
        valid(issued)
        git("update-ref", "--no-deref", "--stdin",
            data=f"verify refs/heads/main {base}\n{action}\n".encode())
        log("EXECUTED")
        if rollback is None:
            verify(git, plan)
            result = "VERIFIED"
        else:
            require(not git("for-each-ref", REF)
                    and git("rev-parse", "refs/heads/main").decode().strip() == base, "READBACK_DRIFT")
            result = "ROLLED_BACK"
        log(result)
        return dict(context, state=result)
    except Denied as exc:
        log("STOPPED", reason=str(exc))
        raise
    except (OSError, subprocess.SubprocessError, HTTPException, ValueError, KeyError, TypeError) as exc:
        log("UNVERIFIED")
        raise Denied("UNVERIFIED") from exc


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", choices=sorted(RECIPES))
    parser.add_argument("--rollback", metavar="PREPARE_ID", help="preview removal of the exact local ref")
    parser.add_argument("--execute", metavar="SIGNED_REQUEST_ID", help="consume one signed preview")
    args = parser.parse_args(argv)
    try:
        home = Path(os.environ.get("PFGAV_REPAIR_HOME", ""))
        require(home.is_absolute(), "PROTECTED_HOME_REQUIRED")
        result = run(home, args.name, args.execute, args.rollback)
    except (Denied, OSError) as exc:
        print(json.dumps(dict(state="STOPPED", reason=str(exc) if isinstance(exc, Denied) else "IO_ERROR")))
        return 1
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
