"""Read-only license monitoring inside Portfolio audit. No issue or content token."""
import argparse
from datetime import datetime, date, timezone
import concurrent.futures
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile

from license_scan import check, scan

ROOT = Path(__file__).resolve().parents[1]
POLICY = ROOT / "policy"


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def digest(value):
    data = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(data.encode("ascii")).hexdigest()


def flags(result, rules):
    problems = set()
    if result.get("scopeErrors"):
        problems.add("FILE_GRANT_REVIEW")
    names = result["notices"]
    if not any("/" not in p and re.match(r"(?i)^(license|copying)(\.|$)", p) for p in names):
        problems.add("ROOT_UNVERIFIED")
    for path, value in result["manifests"].items():
        if value == {"workspace": True}:
            value = result["manifests"].get("Cargo.toml")
        if check(value) in rules["review"]:
            problems.add("MANIFEST_REVIEW")
        if path.endswith("/package.json") or path == "package.json":
            lock = path[:-len("package.json")] + "package-lock.json"
            if lock in result["manifests"] and value != result["manifests"][lock]:
                problems.add("LOCK_MISMATCH")
    for expressions in result["spdx"].values():
        if any(check(e) in rules["review"] for e in expressions):
            problems.add("SPDX_REVIEW")
    for _, _, version, license_id, _ in result["dependencies"]:
        if not version or check(license_id) in rules["review"]:
            problems.add("DEPENDENCY_UNKNOWN")
        elif check(license_id) in rules["restricted"]:
            problems.add("DISTRIBUTION_REVIEW")
    if result["declared"] and not result["dependencies"]:
        problems.add("RESOLUTION_REQUIRED")
    if result["limitations"]:
        problems.add("COVERAGE_REVIEW")
    if result["assets"].get("vendor") and not any(
            "/" in p or "third" in p.lower() or "notice" in p.lower() for p in names):
        problems.add("VENDOR_NOTICE_REVIEW")
    return sorted(problems)


def fingerprints(result):
    return {k: digest(result[k]) for k in
            ("notices", "manifests", "spdx", "locks", "dependencies", "assets", "readme", "submodules")}


def drift(row, prior, current):
    changes = []
    if not prior:
        return ["ADMISSION_REQUIRED"]
    for k in ("id", "name", "archived", "fork", "license", "default_branch"):
        if row.get(k) != prior.get(k):
            changes.append(k.upper() + "_CHANGED")
    for key, value in fingerprints(current).items():
        if value != prior["fingerprints"].get(key):
            changes.append(key.upper() + "_CHANGED")
    if current.get("scopeErrors"):
        changes.append("FILE_GRANT_REVIEW")
    for path, oid in prior["boundaries"].items():
        if current["notices"].get(path) != oid:
            changes.append("BOUNDARY_CHANGED")
            break
    return sorted(changes)


def changed_components(repo, sha, refs):
    """Pin whole trees so replacement at an unchanged vendor path is observable."""
    if not refs:
        return False
    raw = subprocess.check_output(["git", "-C", str(repo), "ls-tree", "-z", sha, "--", *refs],
                                  timeout=30)
    actual = {}
    for row in raw.split(b"\0"):
        if row:
            meta, path = row.split(b"\t", 1)
            actual[path.decode("utf8")] = meta.split()[2].decode("ascii")
    return actual != refs


def observe(row, prior, rules, source=None):
    name, sha = row["name"], row["default_branch_sha"]
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", name) or name in {".", ".."}:
        raise ValueError("unsafe repository")
    if not isinstance(sha, str) or not re.fullmatch("[0-9a-f]{40}", sha):
        raise ValueError("missing revision")
    with tempfile.TemporaryDirectory() as work:
        repo = source or work
        if not source:
            subprocess.run(["git", "init", "--quiet", "--bare", work], check=True, timeout=15)
            subprocess.run(["git", "-C", work, "fetch", "--quiet", "--depth=1", "--no-tags",
                            "https://github.com/styayur/" + name + ".git", sha],
                           check=True, timeout=180, stderr=subprocess.DEVNULL)
        current = scan(repo, sha)
        refs = load(POLICY / "component-objects.json").get(name, {})
        replaced = changed_components(repo, sha, refs)
    changes = drift(row, prior, current)
    if replaced:
        changes.append("COMPONENT_OBJECT_CHANGED")
    return dict(id=row["id"], name=name, head=sha, changes=changes,
                review=flags(current, rules), fingerprints=fingerprints(current))


def check_exemptions(records, scope, today):
    seen = set()
    for item in records:
        key = (item["repositoryId"], item["scope"])
        if (key in seen or key[0] not in scope.values()
                or any(not item[field].strip() for field in ("scope", "owner", "reason", "evidence"))
                or date.fromisoformat(item["expires"]) <= today):
            raise ValueError("expired, duplicate, incomplete or unadmitted exemption")
        seen.add(key)


def monitor(directory):
    scope = load(POLICY / "observation-scope.json")
    prior = {r["id"]: r for r in load(POLICY / "license-inventory.json")["repositories"]}
    # Retain the historical evidence name. Compare the two reviewed renames
    # only after the current public scope and numeric identity are checked.
    from license_transition import RENAMES, historical_scope
    historical_scope(scope)
    for current, (rid, original) in RENAMES.items():
        if rid in prior and prior[rid]["name"] == original:
            prior[rid] = dict(prior[rid], name=current)
    rules = load(POLICY / "license-compatibility.json")
    rows = load(directory / "portfolio-inventory.json")["repositories"]
    if (len(rows) != len(scope) or {r["name"]: r["id"] for r in rows} != scope
            or any(r["private"] is not False or r["visibility"] != "PUBLIC" for r in rows)):
        raise ValueError("public scope mismatch")

    def collect(row):
        try:
            return observe(row, prior.get(row["id"]), rules)
        except (OSError, ValueError, subprocess.SubprocessError):
            return dict(id=row["id"], name=row["name"], changes=["SCAN_INCOMPLETE"], review=[])

    with concurrent.futures.ThreadPoolExecutor(4) as workers:
        observations = list(workers.map(collect, sorted(rows, key=lambda r: r["id"])))
    report = {"repositories": observations, "absentIds": sorted(set(prior) - set(scope.values()))}
    (directory / "license-observations.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    counts = {k: sum(bool(r[k]) for r in observations) for k in ("changes", "review")}
    print(json.dumps(counts))
    check_exemptions(load(POLICY / "license-exemptions.json")["exemptions"], scope,
                     datetime.now(timezone.utc).date())
    if report["absentIds"] or counts["changes"]:
        raise SystemExit("Unreviewed license inputs or incomplete scan. Review the observation artifact.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    monitor(parser.parse_args().directory)
