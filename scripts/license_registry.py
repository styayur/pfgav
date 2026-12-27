"""Rebuild reviewed inventory from public snapshot records without network access."""
import gzip
import json
import sys
from pathlib import Path

from license_audit import POLICY, ROOT, flags, fingerprints, load
from license_scan import check

EVIDENCE = ROOT / "evidence/licensing"


def read(path):
    with gzip.open(path, "rt", encoding="utf8") as f:
        return json.load(f)


def encode(value):
    return json.dumps(value, indent=2, ensure_ascii=False, sort_keys=True) + "\n"


def build():
    scope = load(POLICY / "observation-scope.json")
    decisions = load(POLICY / "license-policy.json")["decisions"]
    rules = load(POLICY / "license-compatibility.json")
    if set(scope) != set(decisions):
        raise ValueError("admission requires a decision")
    rows = []
    for name, rid in sorted(scope.items()):
        record = read(EVIDENCE / (name + ".json.gz"))
        source = record["source"]
        row = record["repository"]
        if (row["visibility"] != "PUBLIC" or row["id"] != rid or row["name"] != name
                or row["default_branch_sha"] != source["head"]):
            raise ValueError("snapshot mismatch")
        # Approved input fingerprints can precede the merge of the hub PR.
        if "reviewedInputs" in record:
            if name != "portfolio-governance":
                raise ValueError("unexpected override")
            source = record["reviewedInputs"]
            row["reviewedCommit"] = source["head"]
        else:
            row["reviewedCommit"] = row["default_branch_sha"]
        notices = source["notices"]
        releases = record["releases"]
        sbom = EVIDENCE / (name + ".spdx.json.gz")
        packages = read(sbom)["packages"] if sbom.exists() else []
        unknown = sum(check(pkg.get("licenseConcluded")) in rules["review"] for pkg in packages)
        row.update(decisions[name], fingerprints=fingerprints(source), boundaries=notices,
                   files=source["files"], review=flags(source, rules), releases=len(releases),
                   latestObserved=releases[0] if releases else None, manifests=source["manifests"],
                   assets={k: len(v) for k, v in source["assets"].items()},
                   graphPackages=len(packages) if packages else None,
                   graphUnresolved=unknown if packages else None,
                   lockedEntries=len(source["dependencies"]), skipped=len(source["limitations"]),
                   licenseHistory=record["history"]["licenseCommits"])
        rows.append(row)
    return {"repositories": rows, "scope": "reviewed-public"}


if __name__ == "__main__":
    path = POLICY / "license-inventory.json"
    output = encode(build())
    if sys.argv[1:] == ["--check"]:
        if output != path.read_text(encoding="utf8"):
            sys.exit("inventory drift")
    elif not sys.argv[1:]:
        path.write_text(output, encoding="utf8", newline="\n")
    else:
        sys.exit("usage: license_registry.py [--check]")
