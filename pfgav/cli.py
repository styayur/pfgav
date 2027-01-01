# SPDX-License-Identifier: AGPL-3.0-only
"""Observe public GitHub repositories and inspect local PFGAV evidence."""

import argparse
import json
import os
from pathlib import Path
import sys
import tempfile

from . import __version__, core, portfolio
from .github import GitHub
from .costs import measure_run
from .measurement import evaluate

CONFIG = Path(".pfgav/config.json")
SNAPSHOT = Path(".pfgav/audit.json")
EXIT = {"PASS": 0, "PARTIAL": 1, "INVALID": 2, "RESTRICTED": 3, "BLOCKED": 4}


class UsageError(ValueError):
    """Fixed diagnostics suitable for display without disclosing input content."""


def parser():
    root = argparse.ArgumentParser(prog="pfgav", description=__doc__)
    root.add_argument("--version", action="version", version=f"pfgav {__version__}")
    root.add_argument("--json", action="store_true", help="use JSON output")
    commands = root.add_subparsers(dest="command", required=True)
    for name, help_text in [
        ("editorial", "check local Git objects from a verified public audit"),
        ("remedy", "derive an offline remediation proposal from a reviewed finding"),
        ("preview", "inspect a remediation proposal without authorizing it"),
        ("batch", "audit reviewed portfolios under a shared anonymous budget"),
        ("policy", "validate and resolve a portable plan or repository contract"),
        ("migrate", "translate a legacy scope without changing its source"),
        ("compare", "compare matched repository IDs in two local results"),
        ("export", "write a verified structured result to a new location"),
        ("init", "prepare a local scope for review, without granting permissions"),
        ("discover", "list verified public repository identities"),
        ("audit", "read public identity, default head and branch protection"),
        ("score", "diagnose risks and coverage from a verified snapshot"),
        ("schedule", "bind one natural workflow run to a local audit and UTC slot"),
        ("costs", "measure one public Actions run attempt and optional recorded charges"),
        ("verify", "validate snapshot integrity, freshness and consistency offline"),
        ("report", "read an audit offline"),
        ("doctor", "check the local installation offline"),
        ("gui", "serve local evidence on 127.0.0.1"),
    ]:
        sub = commands.add_parser(name, help=help_text, description=help_text)
        if name != "gui":
            sub.add_argument("--json", action="store_true", default=argparse.SUPPRESS)
        if name == "editorial":
            sub.add_argument("snapshot", type=Path)
            sub.add_argument("root", type=Path, help="parent of trusted local clones named by repository")
            sub.add_argument("--baseline", type=Path)
            sub.add_argument("--reviews", type=Path, help="private reading receipts and pinned module inputs")
            sub.add_argument("--evidence", type=Path, help="local editorial history and review inputs")
            sub.add_argument("--policy", type=Path)
            sub.add_argument("--output", type=Path)
        if name in ("remedy", "preview"):
            sub.add_argument("file", type=Path)
        if name in ("batch", "policy", "migrate"):
            sub.add_argument("plan", type=Path)
        if name in ("batch", "migrate", "export", "remedy"):
            sub.add_argument("--output", type=Path, required=True)
        if name == "batch":
            sub.add_argument("--cache", type=Path)
        if name == "verify":
            sub.add_argument("--plan", type=Path)
        if name == "compare":
            sub.add_argument("before", type=Path)
            sub.add_argument("after", type=Path)
        if name == "export":
            sub.add_argument("snapshot", type=Path)
        if name == "score":
            sub.add_argument("--evidence", type=Path, help="local PGI evidence manifest and receipts")
        if name == "schedule":
            sub.add_argument("snapshot", type=Path)
            sub.add_argument("workflow_id", type=int)
            sub.add_argument("run_id", type=int)
            sub.add_argument("due", help="UTC YYYY-MM-DDTHH:MM:SSZ")
            sub.add_argument("window_seconds", type=int)
            sub.add_argument("--output", type=Path, required=True)
        if name == "costs":
            sub.add_argument("target", metavar="OWNER/REPO")
            sub.add_argument("run_id", type=int)
            sub.add_argument("--billing", type=Path, help="local charge for this exact run attempt")
            sub.add_argument("--budget", type=int, default=60)
        if name in ("init", "audit", "discover"):
            sub.add_argument("target", nargs=None if name == "discover" else "?", metavar="OWNER[/REPO]")
            sub.add_argument("--budget", type=int, help="maximum GET attempts including retries (default 60)")
        if name in ("init", "audit"):
            default = CONFIG if name == "init" else SNAPSHOT
            sub.add_argument("--output", type=Path, default=default, help=f"local file (default {default})")
        if name == "audit":
            sub.add_argument("--workers", type=int, default=1, choices=range(1, 5))
            sub.add_argument("--config", type=Path, help="reviewed subset (default .pfgav/config.json without a target)")
            sub.add_argument("--scope", type=Path, help="exact NAME to ID map for OWNER")
            sub.add_argument("--admissions", type=Path, help="repository admissions for --scope")
            sub.add_argument("--contract", type=Path, help="governance contract for OWNER/REPO")
            sub.add_argument("--blockers", type=Path, help="local list of reviewed GHSA blockers")
        if name in ("verify", "score", "report", "gui"):
            sub.add_argument("snapshot", nargs="?", type=Path, default=SNAPSHOT)
        if name == "gui":
            sub.add_argument("--remediation", type=Path, help="optional operator status export")
            sub.add_argument("--port", type=int, default=8765, help="0 for an automatically allocated port")
    return root


def _contract(path):
    return portfolio.contract(core.read_json(path))


def _write_new(path, value):
    if path.is_symlink() or path.exists():
        raise UsageError("Choose a new output path")
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"))
    if len(encoded) > 16 * 1024**2:
        raise UsageError("Split the batch into smaller plans")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        stream.write(encoded)


def _audit(args):
    options = {}
    limit = 10_000
    if args.target is None:
        if args.scope or args.admissions or args.contract:
            raise ValueError("--scope or --contract needs a target")
        config = core.read_json(args.config or CONFIG)
        if not config.get("owner") or not config.get("repositories"):
            raise UsageError("Specify OWNER[/REPO] or review the owner and public ID map in your config")
        if set(config) - {"owner", "repositories", "profiles", "budget"}:
            raise ValueError("unknown configuration key")
        owner, repo = core.target(config["owner"])
        if repo or not isinstance(config.get("profiles", {}), dict):
            raise ValueError("invalid owner or profiles")
        options.update(expected=config["repositories"], profiles=config.get("profiles"))
        core.check_scope(options["expected"])
        limit = GitHub(config.get("budget", 60)).budget
    else:
        owner, repo = core.target(args.target)
        if args.config or (args.admissions and not args.scope):
            raise ValueError("conflicting target and configuration")
        if args.scope:
            if repo:
                raise ValueError("--scope needs OWNER only")
            expected = core.read_json(args.scope)
            core.check_scope(expected)
            options.update(expected=expected, exact=True)
            if args.admissions:
                records = core.read_json(args.admissions)["repositories"]
                options["profiles"] = {key.split("/", 1)[1]: record["profile"] for key, record in records.items()
                                       if key.startswith(owner + "/")}
                if not options["profiles"]:
                    raise ValueError("no admissions for this owner")
        if args.contract:
            if not repo:
                raise ValueError("--contract needs OWNER/REPO")
            contract = _contract(args.contract)
            options.update(contract=contract, profiles={repo: contract["profile"]})
            limit = contract["cost"]["max_gets"]
    budget = min(limit, 60) if args.budget is None else args.budget
    if budget > limit:
        raise UsageError("Budget exceeds the configured limit")
    if args.blockers:
        options["blockers"] = core.read_json(args.blockers)
        if not isinstance(options["blockers"], list):
            raise ValueError("expected a list")
    path = args.output
    if path.is_symlink() or path.is_dir():
        raise ValueError("unsafe output")
    if path.exists() and path != SNAPSHOT:
        old = core.read_json(path)
        if (old.get("schema"), old.get("policy")) not in ((1, core.LEGACY), (2, core.POLICY)):
            raise ValueError("output is not an audit")
    result = core.audit(GitHub(budget), owner, repo, cache=path, workers=args.workers, **options)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False, encoding="utf-8") as stream:
        temp = Path(stream.name)
        try:
            json.dump(result, stream, indent=2)
        except OSError:
            stream.close()
            temp.unlink(missing_ok=True)
            raise
    try:
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)
    return result


def _inventory(args):
    client = GitHub(60 if args.budget is None else args.budget)
    owner, rows, issues = "", [], set()
    if args.command == "init" and args.output.exists():
        raise UsageError("Configuration already exists. Use --output to review a separate file")
    if args.target:
        owner, repo = core.target(args.target)
        rows, issues = core.discover(client, owner, repo)
    status = ("BLOCKED" if {"identity", "redirect"} & issues else "RESTRICTED" if "restricted" in issues
              else "PARTIAL" if issues else "PASS")
    config = dict(owner=owner, repositories={r["name"]: r["id"] for r in rows},
                  profiles={}, budget=client.budget)
    result = dict(status=status, requests=client.requests, issues=sorted(issues), **config)
    if args.command == "init" and not issues:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8") as stream:
            json.dump(config, stream, indent=2)
        result.update(plan="Review owner, public name/ID pairs, profiles and budget before running pfgav audit.",
                      output=str(args.output))
    return result


def _run(args):
    if args.command == "editorial":
        from .editorial import review
        snapshot = core.load_snapshot(args.snapshot)
        previous = core.read_json(args.baseline) if args.baseline else None
        policy = core.read_json(args.policy) if args.policy else {}
        evidence = core.read_json(args.evidence) if args.evidence else None
        reviews = core.read_json(args.reviews) if args.reviews else None
        result = review(snapshot, args.root, policy, previous, evidence=evidence, reviews=reviews)
        if args.output:
            _write_new(args.output, result)
        return result
    if args.command in ("remedy", "preview"):
        from .praxis import proposal, validate
        data = core.read_json(args.file)
        if args.command == "remedy":
            plan = proposal(**data)
            _write_new(args.output, plan)
        else:
            plan = validate(data)
        return dict(status="PASS", plan=plan, authorization="UNVERIFIED")
    if args.command == "audit":
        return _audit(args)
    if args.command in ("discover", "init"):
        return _inventory(args)
    if args.command == "costs":
        return measure_run(GitHub(args.budget), args.target, args.run_id,
                           billing=core.read_json(args.billing) if args.billing else None)
    if args.command == "doctor":
        package = Path(__file__).parent
        policy = core.read_json(package / "specification.json")
        assets = all((package / "web" / name).is_file() for name in ("app.js", "app.css", "index.html"))
        return dict(status="PASS" if assets and policy["sections"] else "BLOCKED",
                    version=__version__, python=sys.version.split()[0], platform=sys.platform,
                    specification=policy["version"], gui_assets=assets)
    if args.command == "compare":
        return portfolio.compare(portfolio.load(args.before), portfolio.load(args.after))
    if args.command in ("migrate", "policy", "batch"):
        plan = core.read_json(args.plan)
        if args.command == "migrate":
            migrated = portfolio.migrate(plan)
            _write_new(args.output, migrated)
            return dict(status="PASS", plan_digest=core.digest(migrated))
        if args.command == "policy":
            if "versioning" in plan:
                return dict(status="PASS", contract_digest=core.digest(portfolio.contract(plan)))
            return dict(status="PASS", plan_digest=core.digest(plan), projects=portfolio.resolve(plan))
        if args.output.exists() or args.output.is_symlink():
            raise UsageError("Choose a new output path")
        result = portfolio.batch(plan, cache=args.cache)
        portfolio.verify(result, plan)
        _write_new(args.output, result)
        return result
    if args.command in ("export", "report", "verify"):
        plan = core.read_json(args.plan) if args.command == "verify" and args.plan else None
        if args.command == "verify" and args.plan and plan is None:
            raise ValueError("invalid plan")
        data = portfolio.load(args.snapshot, plan)
        if args.command == "export":
            _write_new(args.output, data)
            return dict(status=data["status"], digest=data["digest"])
        if data["schema"] == portfolio.BATCH and args.command == "verify":
            return dict(status=data["status"], integrity="VERIFIED", digest=data["digest"],
                        projects=len(data["results"]), plan_bound=plan is not None)
    else:
        data = core.load_snapshot(args.snapshot)
    if args.command == "schedule":
        from .schedule import collect
        if args.output.exists():
            raise UsageError("Choose a new evidence file")
        result, proof = collect(GitHub(2), data, args.workflow_id, args.run_id,
                                args.due, args.window_seconds)
        with args.output.open("x", encoding="utf-8") as stream:
            json.dump(proof, stream, indent=2)
        return result
    if args.command == "score":
        report = evaluate(data, core.read_json(args.evidence)) if args.evidence else data["pgi"]
        return dict(status=data["status"], **report)
    if args.command == "verify":
        return dict(status=data["status"], integrity="VERIFIED", digest=data["digest"],
                    observed_at=data["observed_at"])
    return data


def _human(data):
    print(data["status"])
    if data.get("schema") == "pfgav-editorial/1":
        print("Public repositories", data["coverage"]["total"], "Incomplete", data["coverage"]["incomplete"])
        print("New errors", data["new_errors"], "Open errors", data["open_errors"], "For review", data["review"])
        if "reading" in data:
            print("Reviewed", data["reading"]["reviewed"], "Pending", data["reading"]["pending"])
    elif "results" in data:
        for item in data["results"]:
            snapshot = item["snapshot"]
            status = snapshot["status"] if snapshot else "UNOBSERVED"
            print(f"{item['portfolio']}  {item['target']}  {status}")
        print(f"GETs {data['requests']} / {data['budget']}  Stop {data['stopped'] or 'none'}")
    elif "governance" in data:
        c = data["coverage"]
        print(f"{data['owner']}  {data['observed_at']}  public heads {c['verified']}/{c['total']}")
        for r in data["repositories"]:
            print(f"{r['status']:10} {r['name']}  {r['sha'] or r['reason']}  protected={r['protected']}")
        print(f"Collector {data['governance']}  Assurance {data['assurance']}  "
              f"External {data['external_blockers']}  Release {data['release_eligibility']}")
        print(f"GETs {data['requests']}  Revalidated {data['reused']}")
        if "conditional" in data:
            hits = data["cache_hit_pct"]
            print(f"Conditional {data['conditional']}  Hit rate {str(hits) + '%' if hits is not None else 'unknown'}"
                  f"  Retries {data['retries']}  Elapsed {data['elapsed_ms']} ms")
        if data["issues"]:
            print("Issues", ", ".join(data["issues"]))
        for item in data["blockers"]:
            print(item["gate"], item["advisory"], "run", item["run_id"])
    elif "metrics" in data:
        print(f"PGI {data['version']}  coverage {data['coverage']}%")
        if "risks" in data:
            print("Observed risks", ", ".join(data["risks"]) or "none observed")
            print("Evidence gaps", ", ".join(data["gaps"]) or "none")
        for metric in data["metrics"]:
            value = metric.get("percent")
            print(metric["id"], metric["state"], "unknown" if value is None else f"{value}%",
                  metric.get("credibility", "legacy"), metric.get("confidence", ""), metric.get("reason", ""))
    else:
        for key, value in data.items():
            if key == "repositories":
                for name, rid in value.items():
                    print(name, rid)
            elif key != "status" and value not in ([], {}):
                print(key, value)


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        if args.command == "gui":
            from .gui import serve
            if not 0 <= args.port <= 65535:
                raise ValueError("invalid port")
            serve(args.snapshot, args.port, args.remediation)
            return 0
        result = _run(args)
    except UsageError as exc:
        result = dict(status="INVALID", error=str(exc))
    except FileNotFoundError:
        result = dict(status="INVALID", error="Missing local file. Check the config, policy or snapshot path")
    except PermissionError:
        result = dict(status="RESTRICTED", error="Local access denied")
    except (ValueError, OSError, TypeError, KeyError, AttributeError, RecursionError):
        result = dict(status="INVALID", error="Check input, paths, scope, budget and snapshot freshness")
    if args.json:
        print(json.dumps(result, sort_keys=True))
    else:
        _human(result)
    return EXIT[result["status"]]
