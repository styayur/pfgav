# SPDX-License-Identifier: AGPL-3.0-only
"""Run from a trusted checkout. No implicit scope, signer, state or write mode."""
import argparse
import json
from pathlib import Path
import sqlite3
import subprocess
import sys

from pfgav.praxis import validate
from .engine import run


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["preview", "authorize", "execute", "status", "verify", "rollback"])
    parser.add_argument("plan", type=Path)
    parser.add_argument("--state", type=Path)
    parser.add_argument("--trust", type=Path)
    args = parser.parse_args(argv)
    try:
        plan = validate(json.loads(args.plan.read_bytes()))
        if args.action == "preview":
            result = {"plan": plan, "state": "PREVIEW", "events": []}
        else:
            if not args.state or not args.trust:
                parser.error("--state and --trust required")
            result = run(plan, args.state, args.trust, args.action)
    except (OSError, KeyError, ValueError, TypeError, sqlite3.Error, subprocess.SubprocessError) as exc:
        reason = str(exc) if isinstance(exc, ValueError) and str(exc).replace("_", "").isupper() else "INVALID_INPUT"
        result = dict(state="DENIED", reason=reason)
    print(json.dumps(result, sort_keys=True))
    return 4 if result["state"] in ("DENIED", "STOPPED", "PAUSED") else int(result["state"].startswith("WAIT"))


if __name__ == "__main__":
    sys.exit(main())
