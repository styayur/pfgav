"""Check release evidence. Findings require review even for unchanged snapshots."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from license_audit import POLICY, load
from license_scan import check


def evaluate(evidence, rules):
    issues = set()
    sha = evidence["commit"]
    if not re.fullmatch("[0-9a-f]{40}", sha) or evidence.get("builtFrom") != sha:
        issues.add("REVISION")
    if not evidence.get("noticesVerified") or not evidence.get("copyrightVerified"):
        issues.add("NOTICES")
    if not evidence.get("distributionReviewed") or not evidence.get("inventoryComplete"):
        issues.add("COVERAGE")
    if not evidence.get("sourceVerified"):
        issues.add("SOURCE")
    if evidence.get("networkService") is not False:
        if evidence.get("deployedCommit") != sha or not evidence.get("sourceLinkVerified"):
            issues.add("NETWORK_SOURCE")
    for item in evidence["packages"]:
        expr = check(item.get("selectedLicense"))
        if (not item.get("version") or not item.get("name") or expr in rules["review"]
                or item.get("use") not in {"build", "bundled", "linked", "external"}
                or not item.get("evidence")):
            issues.add("UNKNOWN_COMPONENT")
        if expr in rules["restricted"] or item.get("compatible") is not True:
            issues.add("COMPATIBILITY")
    return sorted(issues)


def verify_source(name, sha, expected):
    if name not in load(POLICY / "observation-scope.json") or not re.fullmatch("[a-f0-9]{40}", sha):
        raise ValueError("unreviewed repository or SHA")
    url = f"https://github.com/styayur/{name}/archive/{sha}.zip"
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "source.zip"
        subprocess.run(["curl", "-fsSL", "--proto", "=https", "--proto-redir", "=https",
                        "--max-time", "180", "-o", str(path), url], check=True, timeout=185)
        with path.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != expected:
                raise ValueError("source digest mismatch")


if __name__ == "__main__":
    evidence = load(Path(sys.argv[1]))
    problems = evaluate(evidence, load(POLICY / "license-compatibility.json"))
    if problems:
        sys.exit(json.dumps(problems))
    verify_source(evidence["name"], evidence["commit"], evidence["sourceSha256"])
    print("Evidence fields and source digest verified. Retain the independent review.")
