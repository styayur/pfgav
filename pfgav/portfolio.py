# SPDX-License-Identifier: AGPL-3.0-only
"""Portable public scopes. Policies describe observations and cannot grant access."""

from pathlib import Path
import re

from . import core, github
from .measurement import PROTECTED

PLAN = "pfgav-plan/1"
BATCH = "pfgav-batch/1"
LABEL = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,63}")
PRIORITY = ("BLOCKED", "RESTRICTED", "PARTIAL", "PASS")


def require(condition):
    if not condition:
        raise ValueError("invalid portfolio policy or result")


def fields(obj, required, optional=()):
    require(isinstance(obj, dict) and set(required) <= obj.keys() <= set(required) | set(optional))


def contract(value):
    fields(value, ("versioning", "profile", "lifecycle", "security", "channels",
                   "verification", "automation", "cost"))
    version = value["versioning"]
    fields(version, ("scheme", "format", "compatibility"))
    require(version["scheme"] in ("semver", "zerover", "calver", "rolling",
                                  "revision", "unversioned", "custom"))
    require(isinstance(value["profile"], str) and value["profile"] in core.PROFILES - {"public"})
    texts = [version["format"], version["compatibility"], value["lifecycle"], value["security"]]
    for key in ("channels", "verification", "automation"):
        require(isinstance(value[key], list))
        texts.extend(value[key])
    require(all(isinstance(s, str) and s.strip() for s in texts))
    fields(value["cost"], ("max_gets",))
    github.GitHub(value["cost"]["max_gets"])
    return value


def migrate(old):
    """Translate a reviewed legacy client config without expanding the scope."""
    fields(old, ("owner", "repositories"), ("profiles", "budget"))
    owner, name = core.target(old["owner"])
    require(not name)
    core.check_scope(old["repositories"])
    profiles = old.get("profiles", {})
    require(isinstance(profiles, dict) and profiles.keys() <= old["repositories"].keys())
    projects = [dict(target=f"{owner}/{key}", repository_id=rid, profile=profiles.get(key, "public"))
                for key, rid in old["repositories"].items()]
    plan = dict(schema=PLAN, max_gets=old.get("budget", 60),
                portfolios=[dict(name=owner, projects=projects)])
    resolve(plan)
    return plan


def _inherit(policy, parent):
    fields(policy, (), ("max_gets", "require_protection"))
    cap = policy.get("max_gets", parent[0])
    protected = policy.get("require_protection", parent[1])
    require(core.valid_id(cap) and cap <= parent[0] and type(protected) is bool
            and (protected or not parent[1]))
    return cap, protected


def resolve(plan):
    """Validate all projects and constraints before the first request."""
    fields(plan, ("schema", "max_gets", "portfolios"), ("policy",))
    require(plan["schema"] == PLAN and isinstance(plan["portfolios"], list) and plan["portfolios"])
    budget = github.GitHub(plan["max_gets"]).budget
    root = _inherit(plan.get("policy", {}), (budget, False))
    targets, ids, names, rows = {}, {}, set(), []
    for group in plan["portfolios"]:
        fields(group, ("name", "projects"), ("policy",))
        name = group["name"]
        require(isinstance(name, str) and LABEL.fullmatch(name) and name.lower() not in names)
        names.add(name.lower())
        group_policy = _inherit(group.get("policy", {}), root)
        require(isinstance(group["projects"], list) and group["projects"])
        seen = set()
        for project in group["projects"]:
            fields(project, ("target", "repository_id"), ("profile", "policy", "contract"))
            target, rid = project["target"], project["repository_id"]
            owner, repo = core.target(target)
            require(repo and core.valid_id(rid) and rid not in seen)
            require(targets.setdefault(target.lower(), rid) == rid and ids.setdefault(rid, target) == target)
            seen.add(rid)
            limit, protected = _inherit(project.get("policy", {}), group_policy)
            spec = contract(project["contract"]) if "contract" in project else None
            profile = project.get("profile", spec["profile"] if spec else "public")
            require(isinstance(profile, str) and profile in core.PROFILES and
                    (not protected or profile in PROTECTED))
            if spec:
                require(profile == spec["profile"])
                limit = min(limit, spec["cost"]["max_gets"])
            rows.append(dict(portfolio=name, target=target, repository_id=rid, profile=profile, limit=limit))
    require(0 < len(rows) <= 500)
    return rows


def _status(results):
    states = {r["snapshot"]["status"] if r["snapshot"] else "PARTIAL" for r in results}
    return next(s for s in PRIORITY if s in states)


def _seal(data):
    return dict(data, digest=core.digest(data))


def batch(plan, *, cache=None, transport=github.request):
    """Collect a portable batch. Retry counts and skipped work consume no hidden budget."""
    projects = resolve(plan)
    policy = core.digest(plan)
    budget = plan["max_gets"]
    previous = {}
    if cache is not None:
        try:
            prior = load(cache)
            if prior.get("plan_digest") == policy:
                previous = {(r["portfolio"], r["target"]): r["snapshot"] for r in prior["results"]}
        except (ValueError, OSError):
            pass
    results = []
    spent = failures = 0
    stop = None
    for project in projects:
        owner, repo = core.target(project["target"])
        available = min(project["limit"], budget - spent)
        snapshot = None
        if available and stop is None:
            client = github.GitHub(available, transport)
            client.outages = failures
            old = previous.get((project["portfolio"], project["target"]))
            snapshot = core.audit(client, owner, expected={repo: project["repository_id"]},
                                  profiles={repo: project["profile"]}, cache=old)
            spent += client.requests
            stop, failures = client.stopped, client.outages
        results.append(dict(project, snapshot=snapshot))
    return _seal(dict(schema=BATCH, results=results, status=_status(results), requests=spent,
                      budget=budget, plan_digest=policy, stopped=stop or ("budget" if not snapshot else None)))


def verify(data, plan=None):
    """Check a batch offline. Supply its plan to verify the complete inventory and policy."""
    fields(data, ("schema", "status", "plan_digest", "digest", "results", "budget", "requests", "stopped"))
    require(data["schema"] == BATCH and data["digest"] == core.digest(
        {k: v for k, v in data.items() if k != "digest"}))
    require(isinstance(data["plan_digest"], str) and core.HEX.fullmatch(data["plan_digest"]))
    require(isinstance(data["results"], list) and 0 < len(data["results"]) <= 500)
    budget = github.GitHub(data["budget"]).budget
    require(data["stopped"] in (None, "rate_limit", "network", "budget"))
    spent = 0
    expected = resolve(plan) if plan is not None else None
    if expected:
        require(core.digest(plan) == data["plan_digest"] and plan["max_gets"] == budget
                and len(expected) == len(data["results"]))
    seen, ids, targets, last = set(), {}, {}, None
    halted = False
    failures = 0
    stop = None
    for index, item in enumerate(data["results"]):
        fields(item, ("portfolio", "target", "repository_id", "profile", "limit", "snapshot"))
        project = {k: v for k, v in item.items() if k != "snapshot"}
        require(not expected or expected[index] == project)
        owner, repo = core.target(item["target"])
        rid, group = item["repository_id"], item["portfolio"]
        require(isinstance(group, str) and LABEL.fullmatch(group) and repo and core.valid_id(rid))
        require((group.lower(), rid) not in seen and ids.setdefault(rid, item["target"]) == item["target"]
                and targets.setdefault(item["target"].lower(), rid) == rid)
        seen.add((group.lower(), rid))
        require(isinstance(item["profile"], str) and item["profile"] in core.PROFILES and
                core.valid_id(item["limit"]) and item["limit"] <= budget)
        if item["snapshot"] is None:
            halted = True
            require(last is not None and data["stopped"] is not None)
            continue
        require(not halted and stop is None)
        snap = core.verify_snapshot(item["snapshot"])
        require(snap["schema"] == 2 and snap["owner"] == owner and snap["coverage"]["total"] == 1
                and snap["budget"] == min(item["limit"], budget - spent) and snap["requests"] >= 1)
        require(snap["repositories"] or snap["issues"])
        # An explicit ID requires one metadata read followed by a branch read.
        calls = snap["requests"] - snap["retries"]
        require(calls in (1, 2))
        if not snap["repositories"]:
            require(calls == 1)
        elif "budget" not in snap["issues"]:
            require(calls == 2)
        require(snap["conditional"] <= (min(2, 1 + snap["retries"]) if calls == 2 else 0))
        require("budget" not in snap["issues"] or snap["requests"] == snap["budget"])
        if "rate_limit" in snap["issues"]:
            stop = "rate_limit"
        if "network" in snap["issues"]:
            require(snap["retries"] >= 1)
            failures = 1 if calls == 2 else failures + 1
            if failures == 3:
                stop = "network"
        elif snap["repositories"] or "budget" not in snap["issues"]:
            failures = 0
        for row in snap["repositories"]:
            require((row["name"], row["id"], row["profile"]) == (repo, rid, item["profile"]))
        spent += snap["requests"]
        last = snap
    require(type(data["requests"]) is int and spent == data["requests"] <= budget)
    require(data["status"] == _status(data["results"]))
    if halted and stop is None:
        require(spent == budget)
        stop = "budget"
    require(data["stopped"] == stop)
    return data


def load(path: Path, plan=None):
    data = core.read_json(path)
    if isinstance(data, dict) and data.get("schema") == BATCH:
        return verify(data, plan)
    require(plan is None)
    return core.verify_snapshot(data)


def compare(before, after):
    """Compare verified inputs by ID. Never rank or infer improvement from missing rows."""
    def records(data):
        if data["schema"] == BATCH:
            verify(data)
            return {(r["portfolio"], r["repository_id"]): r["snapshot"] for r in data["results"]}
        core.verify_snapshot(data)
        return {("", r["id"]): data for r in data["repositories"]}

    left, right = records(before), records(after)
    same = before.get("plan_digest") == after.get("plan_digest") and before["schema"] == after["schema"]
    changes = []
    for group, rid in sorted(left.keys() | right.keys()):
        a, b = left.get((group, rid)), right.get((group, rid))
        def facts(snapshot):
            if not snapshot:
                return None
            row = next((r for r in snapshot["repositories"] if r["id"] == rid), None)
            if not row:
                return None
            return dict(archived=row["archived"], target=snapshot["owner"] + "/" + row["name"], sha=row["sha"],
                        profile=row["profile"], status=row["status"], protected=row["protected"])
        one, two = facts(a), facts(b)
        matched = bool(same and one and two and one["sha"] and two["sha"]
                       and a["inputs"] == b["inputs"] and one["target"] == two["target"]
                       and a["coverage"]["complete"] and b["coverage"]["complete"])
        changes.append(dict(portfolio=group, repository_id=rid, before=one, after=two,
                            comparable=matched, changed=(one != two) if matched else None))
    states = {before["status"], after["status"]}
    if not changes or not all(x["comparable"] for x in changes):
        states.add("PARTIAL")
    return dict(status=next(s for s in PRIORITY if s in states), changes=changes,
                before_digest=before["digest"], after_digest=after["digest"])
