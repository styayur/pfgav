"""Owner-side reconciler. No checkout, untrusted commands or central write token."""
import argparse
import base64
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]
# Every supported edit is a reviewed (repository, input blob, policy blob, literal) tuple.
RECIPES = {
    "ripple": ("33576bc4226c403768317315b556f63c4395fc7d",
               "e778c570e49f724aecce9ccaae698fc38738ea65",
               "For vulnerabilities, [report privately](SECURITY.md) and use a synthetic vault for examples."),
    "pearlite727": ("ac22130ce5f9bb7408c52877e222a118ca9ae824",
                     "673e74e1cb9096f4cf356b8ffcc502cc6ac0f559",
                     "如发现安全漏洞，请按[安全报告指引](SECURITY.md)私下提交，避免公开个人存档。"),
}


class Stop(Exception):
    """A state requiring another observation or an owner decision."""


def require(condition, state):
    if not condition:
        raise Stop(state)


def api(path, method="GET", **fields):
    command = ["gh", "api", "--hostname", "github.com", path]
    if method != "GET":
        command.extend(["-X", method, "--input", "-"])
    for attempt in range(3):
        try:
            result = subprocess.run(command, input=json.dumps(fields).encode() if fields else None,
                                    capture_output=True, timeout=35)
        except subprocess.TimeoutExpired:
            result = None
        if result and not result.returncode:
            return json.loads(result.stdout)
        if result and any(code in result.stderr for code in (b"HTTP 401", b"HTTP 403")):
            raise Stop("ACCESS_OR_RATE_LIMIT")
        if result and any(code in result.stderr for code in (b"HTTP 409", b"HTTP 422", b"HTTP 405")):
            raise Stop("RECONCILE_CONFLICT")
        if method != "GET":
            raise Stop("WRITE_UNCONFIRMED")
        if attempt < 2:
            time.sleep(2 ** attempt)
    raise Stop("READ_UNAVAILABLE")


def blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def plan(name, raw, policy):
    expected, approved, line = RECIPES[name]
    require(policy == approved, "POLICY_CHANGED")
    if raw.endswith((line + "\n").encode()) or raw.endswith((line + "\r\n").encode()):
        raise Stop("ALREADY_PRESENT")
    require(blob(raw) == expected and b"SECURITY.md" not in raw, "INPUT_CHANGED")
    eol = b"\r\n" if b"\r\n" in raw else b"\n"
    return raw.rstrip(b"\r\n") + eol * 2 + line.encode() + eol


def ready(pr, head, base, checks, required):
    require(pr["head"]["sha"] == head and pr["base"]["sha"] == base, "STALE")
    require(pr["state"] == "open" and not pr["draft"] and pr["mergeable_state"] == "clean"
            and pr["mergeable"] is True, "WAIT_NATIVE")
    require(checks["total_count"] == len(checks["check_runs"]) > 0, "INCOMPLETE")
    require(all(c["head_sha"] == head and c["conclusion"] == "success"
                and c["status"] == "completed" for c in checks["check_runs"]), "WAIT_NATIVE")
    have = {(c["name"], c["app"]["id"]) for c in checks["check_runs"]}
    require(required and required <= have, "MISSING_REQUIRED")


def reconcile(name, mode, receipt, call=api):
    scope = json.loads((ROOT / "policy/observation-scope.json").read_text())
    rid = scope[name]
    repo = "styayur/" + name
    prefix = "repos/" + repo

    def request(path="", *args, **fields):
        return call(prefix + path, *args, **fields)

    def content(ref):
        row = request("/contents/README.md?ref=" + ref)
        data = base64.b64decode(row["content"])
        require(row["type"] == "file" and row["sha"] == blob(data), "BAD_BLOB")
        return data

    meta = request()
    require(meta["id"] == rid and meta["full_name"] == repo and not meta["private"]
            and not meta["fork"] and not meta["archived"] and meta["default_branch"] == "main",
            "SCOPE_CHANGED")
    branch = request("/branches/main")
    base = branch["commit"]["sha"]
    receipt.update(base=base, repository_id=rid)
    require(branch["protected"] and request("/private-vulnerability-reporting")["enabled"],
            "CONTROL_CHANGED")
    rules = request("/rules/branches/main")
    required = {(c["context"], c["integration_id"]) for r in rules if r["type"] == "required_status_checks"
                and r["parameters"]["strict_required_status_checks_policy"]
                for c in r["parameters"]["required_status_checks"]}
    require(required and all(type(app) is int and app > 0 for _, app in required)
            and any(r["type"] == "pull_request" for r in rules), "CONTROL_CHANGED")
    key = "maintenance/security-link-" + RECIPES[name][0][:12]
    receipt["branch"] = key
    existing = request("/pulls?state=all&head=styayur:" + key + "&per_page=2")
    require(len(existing) <= 1, "DUPLICATE")
    policy = request("/contents/SECURITY.md?ref=" + base)["sha"]
    if existing:
        prior = existing[0]
        receipt["pr"] = prior["html_url"]
        require(prior["head"]["repo"]["id"] == rid and prior["head"]["ref"] == key
                and prior["base"]["ref"] == "main" and prior["user"]["id"] == 324560549, "FOREIGN_PR")
    if existing and existing[0]["merged_at"]:
        pr = existing[0]
        receipt.update(pr=pr["html_url"], merged=pr["merge_commit_sha"], head=pr["head"]["sha"])
        expected = plan(name, content(pr["base"]["sha"]), policy)
        require(content(pr["merge_commit_sha"]) == expected and content(base) == expected, "READBACK_DRIFT")
        checks = request("/commits/" + pr["head"]["sha"] + "/check-runs?per_page=100")
        passed = {(c["name"], c["app"]["id"]): c["id"] for c in checks["check_runs"]
                  if c["head_sha"] == pr["head"]["sha"] and c["conclusion"] == "success"}
        require(required <= passed.keys(), "MISSING_REQUIRED")
        receipt["checks"] = sorted(passed[k] for k in required)
        return "VERIFIED"
    target = plan(name, content(base), policy)
    receipt.update(target=blob(target), risk="DOC_LINK_ONLY")
    if mode == "plan":
        return "PLAN"
    require(call("user")["id"] == 324560549, "OWNER_SESSION_REQUIRED")
    if not existing:
        require(not request("/pulls?state=open&per_page=1"), "ACTIVE_WORK")
        refs = request("/git/matching-refs/heads/" + key)
        if not refs:
            request("/git/refs", "POST", ref="refs/heads/" + key, sha=base)
        ref = request("/git/ref/heads/" + key)["object"]["sha"]
        if ref == base:
            request("/contents/README.md", "PUT", message="Link the private vulnerability reporting guide",
                    content=base64.b64encode(target).decode(), sha=RECIPES[name][0], branch=key)
        head = request("/git/ref/heads/" + key)["object"]["sha"]
    else:
        require(prior["state"] == "open", "RETIRED")
        head = prior["head"]["sha"]
    receipt["head"] = head
    commit = request("/commits/" + head)
    require([p["sha"] for p in commit["parents"]] == [base] and commit["author"]["id"] == 324560549,
            "STALE_OR_FOREIGN")
    require([(f["filename"], f["status"]) for f in commit["files"]] == [("README.md", "modified")]
            and content(head) == target, "UNEXPECTED_DIFF")
    if not existing:
        pr = request("/pulls", "POST", title="Link the private vulnerability reporting guide",
                     head=key, base="main", body="README only. Point users to the existing SECURITY.md instructions.")
        receipt["pr"] = pr["html_url"]
        return "PR_CREATED"
    path = "/pulls/" + str(prior["number"])
    checks = request("/commits/" + head + "/check-runs?per_page=100")
    receipt["checks"] = [c["id"] for c in checks["check_runs"]]
    ready(request(path), head, base, checks, required)
    if mode != "merge":
        return "READY"
    result = request(path + "/merge", "PUT", sha=head, merge_method="squash")
    require(result["merged"] is True, "MERGE_UNCONFIRMED")
    receipt["merged"] = result["sha"]
    require(request(path)["merged"] and content(result["sha"]) == target
            and content(request("/branches/main")["commit"]["sha"]) == target, "READBACK_DRIFT")
    return "VERIFIED"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", choices=sorted(RECIPES))
    parser.add_argument("--mode", choices=["plan", "propose", "merge"], default="plan")
    parser.add_argument("--journal", required=True, type=Path)
    args = parser.parse_args()
    event = dict(repository=args.repository, mode=args.mode, at=datetime.now(timezone.utc).isoformat())
    with args.journal.open("a", encoding="utf-8") as journal:
        try:
            event["state"] = reconcile(args.repository, args.mode, event)
        except Stop as stop:
            event["state"] = str(stop)
        except (TypeError, ValueError, KeyError, OSError):
            event["state"] = "UNVERIFIED"
        print(json.dumps(event), file=journal, flush=True)
        print(json.dumps(event))
    if event["state"] not in {"VERIFIED", "PR_CREATED", "PLAN", "READY", "ALREADY_PRESENT"}:
        raise SystemExit(1)
