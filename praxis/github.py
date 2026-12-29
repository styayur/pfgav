# SPDX-License-Identifier: AGPL-3.0-only
"""Bound GitHub.com transport. No redirects, raw URLs, checkout or execution of target code."""
import base64
from http.client import HTTPSConnection, HTTPException
import json
import re
import subprocess
from urllib.parse import quote

from pfgav.praxis import SHA, digest, patch, proposal, require, validate

COMMIT = """
mutation($input:CreateCommitOnBranchInput!){
  createCommitOnBranch(input:$input){commit{oid}}
}
"""


class Interrupted(Exception):
    """Reconcile by reading remote state before attempting another write."""


class GitHub:
    def __init__(self, plan):
        self.plan = validate(plan)
        self.root = "/repos/" + plan["repository"]
        self.calls = 0
        self.token = None

    def _request(self, method, path, payload=None, missing=False):
        if self.token is None:
            self.token = subprocess.check_output(
                ["gh", "auth", "token", "--hostname", "github.com"], timeout=10,
                stderr=subprocess.DEVNULL, text=True).strip()
        conn = HTTPSConnection("api.github.com", timeout=20)
        self.calls += 1
        try:
            conn.request(method, path, body=json.dumps(payload).encode() if payload else None,
                         headers={"Authorization": "Bearer " + self.token, "User-Agent": "pfgav-praxis",
                                  "Accept": "application/vnd.github+json", "Content-Type": "application/json"})
            response = conn.getresponse()
            if missing and response.status == 404:
                return None
            if response.status == 429 or response.getheader("Retry-After") or response.getheader("X-RateLimit-Remaining") == "0":
                raise Interrupted("RATE_LIMIT")
            if response.status not in (200, 201):
                raise Interrupted("HTTP_" + str(response.status))
            result = json.loads(response.read(4_000_000))
            if isinstance(result, dict) and result.get("errors"):
                raise Interrupted("GRAPHQL")
            return result
        except (HTTPException, OSError, json.JSONDecodeError) as exc:
            raise Interrupted("TRANSPORT") from exc
        finally:
            conn.close()

    def get(self, suffix, missing=False):
        return self._request("GET", self.root + suffix, missing=missing)

    def main(self):
        p = self.plan
        meta = self.get("")
        require(meta["full_name"] == p["repository"] and meta["id"] == p["repository_id"]
                and meta["owner"]["id"] == p["owner_id"] and meta["visibility"] == "public"
                and not any(meta[k] for k in ("private", "fork", "archived", "disabled", "mirror_url"))
                and meta["default_branch"] == "main", "IDENTITY_DRIFT")
        b = self.get("/branches/main")
        require(b["name"] == "main" and b["protected"], "PROTECTION")
        # A stricter native policy can always reject the merge. Never use admin bypass.
        if "merge" in p["operations"]:
            protection = self.get("/branches/main/protection")
            rules = protection["required_status_checks"]
            require(rules["strict"] and protection["enforce_admins"]["enabled"]
                    and sorted(c["context"] for c in rules["checks"] if c["app_id"] == 15368) == p["checks"]
                    and len(rules["checks"]) == len(p["checks"])
                    and protection.get("required_pull_request_reviews") is not None, "POLICY_DRIFT")
        return b["commit"]["sha"]

    def read(self, path, sha):
        item = self.get("/contents/" + path + "?ref=" + sha)
        require(item["type"] == "file" and item["path"] == path and item["encoding"] == "base64"
                and item["size"] <= 500000 and not item.get("target"), "FILE")
        return base64.b64decode(item["content"]).decode()

    def inputs(self):
        p = self.plan
        path, base = p["scope"][0], p["base"]
        text = self.read(path, base)
        recipe, change = p["recipe"], p["change"]
        if recipe == "release-link":
            source = self.get("/releases/latest")["tag_name"]
        elif recipe == "action-pin":
            require(re.fullmatch(r"[\w-]+/[\w.-]+@" + SHA, change["new"]))
            action, revision = change["new"].split("@")
            require(".." not in action)
            source = self._request("GET", f"/repos/{action}/commits/{revision}")["sha"]
        elif recipe == "ci-path":
            require(re.fullmatch(r"(?:[\w-]+/)*(?:package-lock\.json|Cargo\.lock|uv\.lock)", change["new"]))
            source = self.read(change["new"], base)
        else:
            source = self.read({"security-link": "SECURITY.md", "baseline": "THIRD_PARTY_NOTICES.md",
                                "evidence": "audit.json"}[recipe], base)
        rebuilt = proposal(**{k: p[k] for k in ("repository", "owner_id", "repository_id", "base",
                           "observed", "authority", "checks", "recipe", "change")},
                           path=path, text=text, source=source, merge="merge" in p["operations"])
        require(rebuilt == p, "EVIDENCE_DRIFT")
        return text, patch(recipe, path, text, source, change)

    def branch(self, name):
        ref = self.get("/git/ref/heads/" + name, missing=True)
        if ref is not None:
            require(ref["ref"] == "refs/heads/" + name and ref["object"]["type"] == "commit", "REF")
            return ref["object"]["sha"]

    def pull(self, branch):
        owner = self.plan["repository"].split("/")[0]
        results = self.get("/pulls?state=all&head=" + quote(owner + ":" + branch, safe=""))
        if not results:
            return None
        require(len(results) == 1, "PR_CONFLICT")
        pr = self.get("/pulls/" + str(int(results[0]["number"])))
        require(pr["base"]["ref"] == "main" and pr["head"]["ref"] == branch
                and pr["head"]["repo"]["id"] == pr["base"]["repo"]["id"] == self.plan["repository_id"]
                and pr["body"] == self.body() and not pr["draft"], "FOREIGN_PR")
        return dict(number=pr["number"], head=pr["head"]["sha"], base=pr["base"]["sha"],
                    merged=pr["merged"], sha=pr["merge_commit_sha"], state=pr["state"],
                    clean=pr["mergeable_state"] == "clean" and pr["mergeable"] is True)

    def body(self):
        return ("Plan " + self.plan["id"] + "\n\n" + self.plan["benefit"] +
                ". One file only. Verify the exact diff and native checks before merge.")

    def delta(self, sha, base, expected):
        """Verify via commit parent, file inventory, tree mode and Git blob independently."""
        c = self.get("/commits/" + sha)
        path = self.plan["scope"][0]
        require(c["sha"] == sha and [x["sha"] for x in c["parents"]] == [base]
                and len(c["files"]) == 1 and c["files"][0]["filename"] == path
                and c["files"][0]["status"] == "modified", "FOREIGN_DELTA")
        tree = self.get("/git/trees/" + c["commit"]["tree"]["sha"] + "?recursive=1")
        require(not tree["truncated"] and any(x["path"] == path and x["mode"] == "100644"
                and x["sha"] == c["files"][0]["sha"] for x in tree["tree"]), "UNSAFE_TREE")
        obj = self.get("/git/blobs/" + c["files"][0]["sha"])
        require(obj["encoding"] == "base64" and digest(base64.b64decode(obj["content"]).decode())
                == expected, "READBACK_FAILED")

    def checks(self, sha):
        result = self.get("/commits/" + sha + "/check-runs?per_page=100")
        jobs = result["check_runs"]
        require(result["total_count"] == len(jobs) and all(j["head_sha"] == sha for j in jobs), "CI_SCOPE")
        wanted = self.plan["checks"]
        matched = [j for j in jobs if j["app"]["id"] == 15368 and j["name"] in wanted]
        if any(j["status"] == "completed" and j["conclusion"] not in ("success", "skipped", "neutral")
               for j in jobs) or any(j["status"] == "completed" and j["conclusion"] != "success" for j in matched):
            return "FAILED"
        if set(j["name"] for j in matched) != set(wanted) or any(j["status"] != "completed" for j in jobs):
            return "WAIT"
        return "PASS"

    def create(self, branch, base):
        self._request("POST", self.root + "/git/refs", {"ref": "refs/heads/" + branch, "sha": base})

    def commit(self, branch, base, content, inverse):
        payload = dict(branch=dict(repositoryNameWithOwner=self.plan["repository"], branchName=branch),
                       expectedHeadOid=base, message=dict(headline=("Revert " if inverse else "") + self.plan["benefit"]),
                       fileChanges=dict(additions=[dict(path=self.plan["scope"][0],
                                             contents=base64.b64encode(content.encode()).decode())]))
        self._request("POST", "/graphql", dict(query=COMMIT, variables={"input": payload}))

    def open(self, branch, inverse):
        title = ("Revert " if inverse else "") + self.plan["benefit"]
        self._request("POST", self.root + "/pulls",
                      dict(title=title, body=self.body(), base="main", head=branch))

    def merge(self, number, head):
        r = self._request("PUT", self.root + f"/pulls/{int(number)}/merge",
                          dict(sha=head, merge_method="squash"))
        require(r["merged"] is True, "MERGE_REFUSED")

    def withdraw(self, number):
        self._request("PATCH", self.root + f"/pulls/{int(number)}", dict(state="closed"))
