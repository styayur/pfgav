"""Operator-only issue reconciliation for verified public package/lock disagreement."""
import argparse
import json
import subprocess

from license_audit import POLICY, load, observe


def reconcile(states, finding):
    if len(states) > 1:
        raise ValueError("multiple managed threads require review")
    if finding is None:
        return None
    if not states:
        return "create" if finding else None
    if states[0] == "closed" and finding:
        return "reopen"
    if states[0] == "open" and not finding:
        return "close"
    return None


def api(endpoint, *args):
    return json.loads(subprocess.check_output(["gh", "api", endpoint, *args], timeout=60))


def sync(name, apply):
    scope = load(POLICY / "observation-scope.json")
    rid = scope[name]
    endpoint = f"repos/styayur/{name}"
    repo = api(endpoint)
    if (repo["id"] != rid or repo["private"] or repo["fork"] or repo["archived"]
            or repo.get("mirror_url") or not repo["has_issues"]):
        raise ValueError("ineligible repository")
    sha = api(endpoint + "/commits/HEAD")["sha"]
    row = dict(repo, default_branch_sha=sha)
    prior, = [r for r in load(POLICY / "license-inventory.json")["repositories"] if r["id"] == rid]
    report = observe(row, prior, load(POLICY / "license-compatibility.json"))
    finding = "LOCK_MISMATCH" in report["review"]
    if not finding and ("COVERAGE_REVIEW" in report["review"] or "MANIFEST_REVIEW" in report["review"]):
        finding = None
    marker = f"<!-- styayur-license:{rid}:lock -->"
    me = api("user")["id"]
    pages = api(endpoint + "/issues?state=all&per_page=100", "--paginate", "--slurp")
    threads = [r for page in pages for r in page if "pull_request" not in r
               and r["user"]["id"] == me and (r["body"] or "").startswith(marker)]
    action = reconcile([r["state"] for r in threads], finding)
    print(name, sha, action)
    if not apply or not action:
        return
    if api(endpoint + "/commits/HEAD")["sha"] != sha:
        raise ValueError("default branch moved")
    if action == "create":
        api(endpoint + "/issues", "-X", "POST", "-f", "title=Review inconsistent package and lock license fields",
            "-f", f"body={marker}\nCheck package.json against its package-lock.json at {sha}. "
            "Confirm the grant before synchronizing metadata. Preserve third-party notices.")
    else:
        api(endpoint + "/issues/" + str(threads[0]["number"]), "-X", "PATCH", "-f",
            "state=" + ("open" if action == "reopen" else "closed"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("name", choices=sorted(load(POLICY / "observation-scope.json")))
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    sync(args.name, args.apply)
