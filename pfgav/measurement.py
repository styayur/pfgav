# SPDX-License-Identifier: AGPL-3.0-only
"""PGI 0.1. Equal-weight research proxies, independent of all release gates."""

PRINCIPLES = tuple(f"P{i:02d}" for i in range(1, 11))
PROTECTED = {"software", "static-site"}


def summarize(states):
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


def measure(rows, complete, issues):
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
