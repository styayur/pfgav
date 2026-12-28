"""Verify signed GitHub release subjects without running publisher code."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.parse import quote

POLICY = Path(__file__).resolve().parents[1] / "policy"
PREDICATE = "https://slsa.dev/provenance/v1"


def statement_matches(record, subject, statement):
    repo = "https://github.com/styayur/" + record["repo"]
    ref = "refs/tags/" + record["tag"]
    path = record["workflow"]
    predicate = statement["predicate"]
    build = predicate["buildDefinition"]
    run = predicate["runDetails"]
    identity = build["internalParameters"]["github"]
    return (
        statement["_type"] == "https://in-toto.io/Statement/v1"
        and statement["predicateType"] == PREDICATE
        and build["buildType"] == "https://actions.github.io/buildtypes/workflow/v1"
        and build["externalParameters"]["workflow"] == dict(path=path, ref=ref, repository=repo)
        and identity["repository_id"] == str(record["repositoryId"])
        and identity["repository_owner_id"] == "324560549"
        and identity["runner_environment"] == "github-hosted"
        and identity["event_name"] == record.get("event", "push")
        and run["builder"]["id"] == f"{repo}/{path}@{ref}"
        and run["metadata"]["invocationId"] == (
            f"{repo}/actions/runs/{record['run']}/attempts/{record['attempt']}")
        and any(dep["uri"] == f"git+{repo}@{ref}" and dep["digest"].get("gitCommit") == record["commit"]
                for dep in build["resolvedDependencies"])
        and [s["digest"].get("sha256") for s in statement["subject"]
             if s["name"] == subject["name"]] == [subject["sha256"]]
    )


def verify(path, record, subject, *, bundle=None, root=None):
    with path.open("rb") as stream:
        actual = hashlib.file_digest(stream, "sha256").hexdigest()
    if actual != subject["sha256"] or path.stat().st_size != subject["size"]:
        raise ValueError("download identity")
    repo = "styayur/" + record["repo"]
    args = ["gh", "attestation", "verify", str(path.resolve()), "--repo", repo,
            "--source-digest", record["commit"], "--source-ref", "refs/tags/" + record["tag"],
            "--signer-workflow", repo + "/" + record["workflow"], "--predicate-type", PREDICATE,
            "--deny-self-hosted-runners", "--format", "json"]
    if bundle is not None:
        args.extend(["--bundle", str(bundle), "--custom-trusted-root", str(root)])
    verified = json.loads(subprocess.check_output(args, stderr=subprocess.DEVNULL, timeout=120))
    if not any(statement_matches(record, subject, r["verificationResult"]["statement"]) for r in verified):
        raise ValueError("signed subject or workflow mismatch")
    return dict(asset=subject["id"], run=record["run"], attempt=record["attempt"],
                sha256=actual, repository=record["repositoryId"], source=record["commit"],
                observed=datetime.now(timezone.utc).isoformat())


def download(record, subject):
    tag, name = record["tag"], subject["name"]
    if (not re.fullmatch(r"v[0-9][a-zA-Z0-9.+-]*", tag)
            or not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.+-]*", name)
            or not 0 < subject["size"] <= 512 * 1024**2):
        raise ValueError("invalid subject")
    url = f"https://github.com/styayur/{record['repo']}/releases/download/{tag}/" + quote(name)
    with TemporaryDirectory() as folder:
        path = Path(folder) / "subject"
        subprocess.run(["curl", "-q", "--proto", "=https", "--proto-redir", "=https", "-fsSL",
                        "--retry", "2", "--max-time", "120", "--max-filesize", str(subject["size"]),
                        "-o", str(path), url], check=True, timeout=380)
        return verify(path, record, subject)


def main(dest):
    scope = json.loads((POLICY / "observation-scope.json").read_bytes())
    records = json.loads((POLICY / "signed-subjects.json").read_bytes())
    evidence = []
    if not records:
        raise ValueError("empty release policy")
    for record in records:
        if scope[record["repo"]] != record["repositoryId"] or not record["subjects"]:
            raise ValueError("repository scope")
        for subject in record["subjects"]:
            evidence.append(download(record, subject))
            print("Verified asset", subject["id"], flush=True)
    dest.write_text(json.dumps(evidence, indent=2), encoding="utf8")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
