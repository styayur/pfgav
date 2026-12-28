# SPDX-License-Identifier: AGPL-3.0-only
"""PGI 0.2. Diagnose individual risks without granting authority or ranking projects."""

from datetime import timedelta
import re

PRINCIPLES = tuple(f"P{i:02d}" for i in range(1, 11))
PROTECTED = {"software", "static-site"}


def summarize(states):
    """Legacy Foundation arithmetic for validating stored 0.1 records only."""
    if set(states) != set(PRINCIPLES) or not set(states.values()) <= {"PASS", "FAIL", "UNKNOWN"}:
        raise ValueError("expected ten PGI states")
    passed = list(states.values()).count("PASS")
    failed = list(states.values()).count("FAIL")
    known = passed + failed
    return {
        "score": round(100 * passed / known, 2) if known else None,
        "coverage": 10 * known,
        "interval": [10 * passed, 100 - 10 * failed],
    }


def measure_v01(rows, complete, issues):
    states = dict.fromkeys(PRINCIPLES, "UNKNOWN")
    native = [r["protected"] for r in rows if r["profile"] in PROTECTED and not r["archived"]]
    if False in native:
        states["P01"] = "FAIL"
    elif native and complete and all(native):
        states["P01"] = "PASS"
    if "budget" in issues:
        states["P07"] = "FAIL"
    elif rows and complete:
        states["P07"] = "PASS"
    metrics = [dict(id=k, state=v, implemented=k in {"P01", "P07"}) for k, v in states.items()]
    return dict(version="0.1", metrics=metrics, **summarize(states))


VERSION = "0.2"
LOCAL = {"M02", "M03", "M05", "M06", "M08", "M09", "M10"}
GAP_STATES = {"restricted": "RESTRICTED", "network": "UNKNOWN", "rate_limit": "UNKNOWN",
              "incomplete": "UNKNOWN"}


def _metric(indicator, source, expected=None, results=None, *, hits=None, reason=None):
    """A counterexample is decisive even when the denominator remains uncertain."""
    results = {} if results is None else results
    failures = [key for key, value in results.items() if value is False]
    missing = [key for key, value in results.items() if value is None]
    reuse = hits is not None
    observed = expected if reuse else len(results) - len(missing)
    full = bool(expected and expected == observed)
    state = ("FAIL" if failures else "UNKNOWN" if not full else
             "OBSERVED" if reuse else "PASS")
    numerator = hits if reuse else observed - len(failures)
    return dict(
        id="P" + indicator[1:], indicator=indicator, implemented=True, state=state,
        source=source, credibility=("UNKNOWN" if not observed else
                                   "LOCAL" if indicator in LOCAL else "DIRECT"),
        confidence=("UNKNOWN" if not observed else
                    "LIMITED" if not full or indicator in LOCAL else "SCOPED"),
        reason=reason or ("counterexample" if failures else "complete" if full else "missing_evidence"),
        expected=expected, observed=observed, hits=hits,
        passed=numerator if observed and not reuse else None,
        failed=len(failures) if observed and not reuse else None,
        failed_units=failures, missing_units=missing,
        percent=round(100 * numerator / expected, 2) if full else None,
    )


def _report(metrics):
    gaps = [m["id"] for m in metrics if m["percent"] is None]
    return dict(
        version=VERSION, risks=[m["id"] for m in metrics if m["state"] == "FAIL"],
        gaps=gaps, coverage=10 * (len(metrics) - len(gaps)),
        maturity={m["id"]: m["percent"] if m["indicator"] != "M04" else None for m in metrics},
        credibility={m["id"]: m["credibility"] for m in metrics},
        metrics=metrics,
    )


def measure(rows, complete, issues, *, eligible=0, reused=0):
    """Derive only facts collected in a bounded public audit."""
    if type(eligible) is not int or type(reused) is not int or not 0 <= reused <= eligible:
        raise ValueError("invalid cache counts")
    if (type(complete) is not bool or (complete and (issues or not rows))
            or len({r["id"] for r in rows}) != len(rows)
            or any(type(r["id"]) is not int or type(r["archived"]) is not bool
                   or (type(r["protected"]) is not bool and (complete or r["protected"] is not None))
                   for r in rows)):
        raise ValueError("conflicting public observations")
    native = {r["id"]: r["protected"] for r in rows
              if r["profile"] in PROTECTED and not r["archived"]}
    budget = False if "budget" in issues else True if complete and rows else None
    direct = {
        "M01": _metric("M01", "branch", len(native) if complete else None, native,
                       reason="no_applicable_profile" if complete and not native else None),
        "M04": _metric("M04", "conditional_get", eligible, hits=reused,
                       reason="reuse_rate" if eligible else "no_conditional_get"),
        "M07": _metric("M07", "collector", 1, {"audit": budget},
                       reason="budget_exhausted" if budget is False else None),
    }
    indicators = ["M" + p[1:] for p in PRINCIPLES]
    return _report([direct.get(m) or _metric(m, "local_receipts") for m in indicators])


def _require(condition):
    if not condition:
        raise ValueError("invalid or conflicting PGI evidence")


def _keys(record, *keys):
    _require(isinstance(record, dict) and record.keys() == set(keys))


def _integer(value, start=0):
    _require(type(value) is int and start <= value < 2 ** 53)


def _sha256(value):
    _require(isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value))


def _rights(items):
    """One grant per permission. An empty list is a reviewed absence of grants."""
    _require(isinstance(items, list))
    result = {}
    for grant in items:
        _require(isinstance(grant, str) and re.fullmatch("[a-z][a-z0-9_-]*:(read|write|admin)", grant))
        scope, level = grant.split(":")
        _require(scope not in result)
        result[scope] = ("read", "write", "admin").index(level)
    return result


def _timestamp(value):
    from .core import instant

    _require(isinstance(value, str) and re.fullmatch(
        "[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", value))
    return instant(value)


def _assess(indicator, plan, facts, at, since):
    """Validate the declared population even when a receipt has gone missing."""
    if indicator == "M02":
        _keys(plan)
        if facts is not None:
            _keys(facts, "observer_connected", "outcome", "candidate_sha256")
            _require(facts["observer_connected"] is False and facts["outcome"] in ("success", "failure"))
            if facts["outcome"] == "success" or facts["candidate_sha256"] is not None:
                _sha256(facts["candidate_sha256"])
            return facts["outcome"] == "success"
    elif indicator == "M03":
        _keys(plan, "role", "allowed")
        _require(plan["role"] in ("observer", "executor"))
        allowed = _rights(plan["allowed"])
        if facts is not None:
            _keys(facts, "effective")
            effective = _rights(facts["effective"])
            return all(level <= allowed.get(scope, -1) and
                       (plan["role"] != "observer" or level == 0)
                       for scope, level in effective.items())
    elif indicator == "M05":
        _keys(plan, "injected")
        _require(isinstance(plan["injected"], str) and plan["injected"] in GAP_STATES)
        if facts is not None:
            _keys(facts, "reported")
            _require(facts["reported"] in ("RESTRICTED", "UNKNOWN", "PASS", "FAIL", "BLOCKED",
                                          "PARTIAL", "NOT_APPLICABLE", "OMITTED"))
            return facts["reported"] == GAP_STATES[plan["injected"]]
    elif indicator == "M06":
        _keys(plan, "due", "window_seconds")
        due = _timestamp(plan["due"])
        _integer(plan["window_seconds"], 1)
        _require(plan["window_seconds"] <= 86400)
        if facts is not None:
            _keys(facts, "run_id", "event", "started", "attempt", "outcome")
            _integer(facts["run_id"], 1)
            _integer(facts["attempt"], 1)
            _require(facts["event"] in ("schedule", "manual", "workflow_dispatch") and
                     facts["outcome"] in ("success", "failure", "cancelled"))
            started = _timestamp(facts["started"])
            _require(since < started <= at and since < due <= at)
            return (facts["event"] == "schedule" and facts["attempt"] == 1 and
                    facts["outcome"] == "success" and
                    0 <= (started - due).total_seconds() <= plan["window_seconds"])
    elif indicator in ("M08", "M10"):
        _keys(plan, "inputs_sha256")
        _sha256(plan["inputs_sha256"])
        if facts is not None:
            condition = "outage_injected" if indicator == "M08" else "detached"
            _keys(facts, "inputs_sha256", "baseline_ok", condition, "after_ok")
            _require(facts["inputs_sha256"] == plan["inputs_sha256"] and
                     facts["baseline_ok"] is True and facts[condition] is True and
                     type(facts["after_ok"]) is bool)
            return facts["after_ok"]
    elif indicator == "M09":
        _keys(plan, "limit_ms")
        _integer(plan["limit_ms"], 1)
        if facts is not None:
            _keys(facts, "elapsed_ms", "stopped")
            _integer(facts["elapsed_ms"])
            _require(type(facts["stopped"]) is bool)
            if not facts["stopped"] and facts["elapsed_ms"] < plan["limit_ms"]:
                return None  # Still inside the agreed stop window.
            return facts["stopped"] and facts["elapsed_ms"] <= plan["limit_ms"]
    return None


def evaluate(snapshot, evidence):
    """Supplement one verified current snapshot with local, unauthenticated facts.

    Call core.load_snapshot first. Only a fresh complete single-repository scope
    accepts local receipts. No provided result can replace direct observations.
    """
    from .core import TTL, digest, instant, now

    _keys(evidence, "version", "audit_digest", "repository_id", "sha",
          "manifest", "manifest_digest", "receipts")
    _integer(evidence["repository_id"], 1)
    current = now()
    _require(snapshot["pgi"]["version"] == evidence["version"] == VERSION and
             snapshot["digest"] == evidence["audit_digest"] and
             snapshot["digest"] == digest({k: v for k, v in snapshot.items() if k != "digest"}) and
             timedelta() <= current - instant(snapshot["observed_at"]) < TTL and
             snapshot["coverage"]["complete"] and len(snapshot["repositories"]) == 1)
    row = snapshot["repositories"][0]
    manifest = evidence["manifest"]
    _require(row["sha"] and (row["id"], row["sha"]) == (evidence["repository_id"], evidence["sha"])
             and isinstance(manifest, dict) and manifest and manifest.keys() <= LOCAL
             and evidence["manifest_digest"] == digest([row["id"], row["sha"], manifest]))
    receipts = {}
    proofs, runs = set(), set()
    _require(isinstance(evidence["receipts"], list))
    for receipt in evidence["receipts"]:
        _keys(receipt, "indicator", "unit", "observed_at", "receipt_sha256", "facts")
        key = (receipt["indicator"], receipt["unit"])
        proof = receipt["receipt_sha256"]
        _sha256(proof)
        at = _timestamp(receipt["observed_at"])
        _require(all(isinstance(x, str) for x in key) and key not in receipts
                 and proof not in proofs and timedelta() <= current - at < TTL
                 and isinstance(receipt["facts"], dict))
        receipts[key] = receipt["facts"], at
        proofs.add(proof)

    metrics = []
    for metric in snapshot["pgi"]["metrics"]:
        m = metric["indicator"]
        if m not in manifest:
            metrics.append(metric)
            continue
        units = manifest[m]
        _require(isinstance(units, dict) and units)
        results = {}
        for unit, plan in sorted(units.items()):
            _require(re.fullmatch("[a-z0-9][a-z0-9._-]{0,63}", unit))
            facts, at = receipts.pop((m, unit), (None, None))
            results[unit] = _assess(m, plan, facts, at, current - TTL)
            if m == "M06" and facts is not None:
                _require(facts["run_id"] not in runs)
                runs.add(facts["run_id"])
        metrics.append(_metric(m, "local_receipts", len(units), results))
    _require(not receipts)
    return dict(_report(metrics), audit_digest=snapshot["digest"],
                manifest_digest=evidence["manifest_digest"], evidence_digest=digest(evidence))
