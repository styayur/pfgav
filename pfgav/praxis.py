# SPDX-License-Identifier: AGPL-3.0-only
"""Offline diagnosis and deterministic remediation proposals. No credentials or writes."""
import difflib
from hashlib import sha256
import json
import re

SCHEMA = "pfgav-remediation/1"
LINK = "See the [security policy](SECURITY.md) for private reporting instructions."
RECIPES = {
    "security-link": "Make the existing private reporting route discoverable",
    "release-link": "Align the documented release with the verified latest tag",
    "action-pin": "Replace one obsolete action revision with its reviewed pin",
    "ci-path": "Use the existing lock file for CI cache invalidation",
    "baseline": "Record an independently reviewed dependency and notice inventory digest",
    "evidence": "Replace duplicate or stale source receipts with one current digest",
}
STEPS = ["branch", "commit", "pull", "withdraw"]
SHA = r"[a-f0-9]{40}"
DIGEST = r"[a-f0-9]{64}"


def require(condition, reason="INVALID"):
    if not condition:
        raise ValueError(reason)


def canonical(data):
    return (json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def digest(value):
    return sha256(value.encode() if isinstance(value, str) else canonical(value)).hexdigest()


def _replace(text, old, new):
    require(old != new and text.count(old) == 1 and new not in text, "AMBIGUOUS_OR_CURRENT")
    return text.replace(old, new)


def patch(recipe, path, text, source, change):
    """Derive a one-file patch from immutable inputs. Never interpret shell or YAML."""
    require(0 < len(text) <= 200000 and 0 < len(source) <= 200000 and "\0" not in text)
    require(set(change) == ({"old", "new"} if recipe in ("release-link", "action-pin", "ci-path") else set()))
    old, new = change.get("old"), change.get("new")
    if recipe == "security-link":
        require(path == "README.md" and "security.md" not in text.lower() and source.strip())
        return text + ("\n" if text.endswith("\n") else "\n\n") + LINK + "\n"
    if recipe == "release-link":
        require(path in ("README.md", "README.zh-CN.md") and source == new)
        require(all(re.fullmatch(r"v\d+\.\d+\.\d+", v) for v in (old, new)))
        return _replace(text, "/releases/tag/" + old + ")", "/releases/tag/" + new + ")")
    if recipe in ("action-pin", "ci-path"):
        require(re.fullmatch(r"\.github/workflows/[\w-]+\.ya?ml", path))
        if recipe == "action-pin":
            require(re.fullmatch(r"[\w-]+/[\w.-]+@" + SHA, old) and
                    new == old.split("@")[0] + "@" + source and re.fullmatch(SHA, source))
            prefix = "uses: "
        else:
            require(all(re.fullmatch(r"(?:[\w-]+/)*(?:package-lock\.json|Cargo\.lock|uv\.lock)", s)
                        for s in (old, new)))
            prefix = "cache-dependency-path: "
        require(re.search(r"(?m)^ +(?:- )?" + re.escape(prefix + old) + r"\r?$", text))
        return _replace(text, prefix + old, prefix + new)
    require(recipe in ("baseline", "evidence") and path == "evidence/" + recipe + ".json")
    # Receipt-only files. Preserve unrelated rows and retain all source/license material.
    rows = json.loads(text)
    require(isinstance(rows, list) and all(isinstance(r, dict) and set(r) == {"subject", "sha256"}
            and re.fullmatch(DIGEST, r["sha256"]) for r in rows))
    subject = "dependency-notices" if recipe == "baseline" else "audit"
    current = {"subject": subject, "sha256": digest(source)}
    require([r for r in rows if r["subject"] == subject] != [current], "CURRENT")
    return json.dumps([r for r in rows if r["subject"] != subject] + [current], indent=2) + "\n"


def proposal(*, repository, owner_id, repository_id, base, recipe, path, text, source,
             observed, authority, checks, change=None, merge=False):
    require(type(merge) is bool and isinstance(checks, list), "INVALID_SCOPE")
    change = {} if change is None else change
    result = patch(recipe, path, text, source, change)
    diff = difflib.unified_diff(text.splitlines(True), result.splitlines(True),
                                "a/" + path, "b/" + path, n=2)
    plan = dict(schema=SCHEMA, repository=repository, repository_id=repository_id, owner_id=owner_id,
                ref="refs/heads/main", base=base, recipe=recipe, change=change, scope=[path],
                risk="LOW", evidence=dict(before=digest(text), after=digest(result), source=digest(source)),
                observed=observed, expires=observed + 3600, authority=authority,
                operations=STEPS + (["merge", "revert"] if merge else []),
                benefit=RECIPES[recipe], checks=sorted(checks),
                acceptance="Exact tree delta, required CI and independent read-back",
                rollback="Withdraw unmerged proposal or submit the exact inverse through native checks",
                preview="".join(diff))
    plan["id"] = digest(plan)
    return validate(plan)


def validate(plan):
    require(set(plan) == set("schema repository repository_id owner_id ref base recipe change scope risk "
                             "evidence observed expires authority operations benefit checks acceptance rollback preview id".split()))
    require(plan["schema"] == SCHEMA and plan["risk"] == "LOW" and plan["ref"] == "refs/heads/main")
    require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}", plan["repository"]))
    require(all(type(plan[k]) is int and plan[k] > 0 for k in ("repository_id", "owner_id", "observed", "expires")))
    require(re.fullmatch(SHA, plan["base"]) and plan["expires"] == plan["observed"] + 3600)
    require(plan["recipe"] in RECIPES and plan["benefit"] == RECIPES[plan["recipe"]])
    require(plan["operations"] in (STEPS, STEPS + ["merge", "revert"]))
    require(plan["operations"] == STEPS or plan["recipe"] == "security-link", "REVIEW_ONLY")
    require(isinstance(plan["scope"], list) and len(plan["scope"]) == 1
            and re.fullmatch(r"README(?:\.zh-CN)?\.md|\.github/workflows/[\w-]+\.ya?ml|evidence/(?:baseline|evidence)\.json",
                             plan["scope"][0]))
    require(set(plan["evidence"]) == {"before", "after", "source"}
            and all(re.fullmatch(DIGEST, v) for v in plan["evidence"].values()))
    require(re.fullmatch(r"[\w.-]{1,80}", plan["authority"]) and isinstance(plan["change"], dict))
    require(isinstance(plan["checks"], list) and plan["checks"] and sorted(set(plan["checks"])) == plan["checks"]
            and all(isinstance(c, str) and 0 < len(c) < 150 for c in plan["checks"]))
    require(all(isinstance(plan[k], str) and 0 < len(plan[k]) <= 200000
                for k in ("acceptance", "rollback", "preview")))
    recipe = plan["recipe"]
    expected = {"security-link": r"README\.md", "release-link": r"README(?:\.zh-CN)?\.md",
                "baseline": r"evidence/baseline\.json", "evidence": r"evidence/evidence\.json"}
    require(re.fullmatch(expected.get(recipe, r"\.github/workflows/[\w-]+\.ya?ml"), plan["scope"][0]))
    require(set(plan["change"]) == ({"old", "new"} if recipe in ("release-link", "action-pin", "ci-path") else set())
            and all(isinstance(v, str) and v for v in plan["change"].values()))
    require(plan["evidence"]["before"] != plan["evidence"]["after"])
    require(plan["id"] == digest({k: v for k, v in plan.items() if k != "id"}), "PLAN_DIGEST")
    return plan


def benchmark(rows, population):
    """One adjudicated observation per subject. Never pool drills and field events."""
    require(population in ("field", "isolated") and all(r["population"] == population for r in rows))
    require(len({r["id"] for r in rows}) == len(rows))

    def rate(outcome, eligible):
        sample = [r[outcome] for r in rows if r[eligible] is True and r.get(outcome) is not None]
        require(all(type(v) is bool for v in sample))
        return dict(numerator=sum(sample), denominator=len(sample), population=population,
                    ratio=sum(sample) / len(sample) if sample else None)

    return dict(population=population, subjects=[r["id"] for r in rows],
                precision=rate("correct", "planned"), false_positive=rate("planned", "negative"),
                incorrect_repair=rate("incorrect", "executed"), verified=rate("verified", "executed"),
                restored=rate("restored", "rollback"), repeat_writes=rate("extra_write", "repeated"),
                observations=[{k: r.get(k) for k in ("id", "elapsed_seconds", "requests", "job_seconds",
                              "cache_saved", "interventions", "charge", "risk_before", "risk_after")} for r in rows])
