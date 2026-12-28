"""Check a public ZIP against source, notices, and an independently signed build."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import tempfile
from urllib.parse import quote
import zipfile

from license_gate import evaluate, verify_source
from license_audit import POLICY, load


def digest(data):
    return hashlib.sha256(data).hexdigest()


def notices(packages, texts):
    output = []
    for p in packages:
        if p["use"] not in {"linked", "bundled"}:
            continue
        raw = texts[p["noticeSha256"]].encode("utf8")
        if not raw.strip() or digest(raw) != p["noticeSha256"]:
            raise ValueError("unverified text")
        output.append(f'{p["name"]} {p["version"]} ({p["selectedLicense"]})\n'.encode() + raw)
    if not output:
        raise ValueError("no reviewed runtime inventory")
    return b"\n\n".join(output)


def bill(path, expected, name, timestamp):
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
            raise ValueError("attachment digest")
    rows = []
    seen = set()
    with zipfile.ZipFile(path) as z:
        if len(z.filelist) > 50000 or sum(i.file_size for i in z.filelist) > 2**30:
            raise ValueError("archive budget")
        for entry in z.filelist:
            key = entry.orig_filename
            if (not key or key != entry.filename or key.casefold() in seen or "\\" in key or ":" in key
                    or key.startswith("/")
                    or ".." in PurePosixPath(key).parts or key.rstrip("/") != str(PurePosixPath(key))
                    or (entry.external_attr >> 16) & 0o170000 == 0o120000):
                raise ValueError("unsafe member")
            seen.add(key.casefold())
            if entry.is_dir():
                continue
            with z.open(entry) as f:
                sha = hashlib.file_digest(f, "sha256").hexdigest()
            rows.append(dict(type="file", name=key, hashes=[dict(alg="SHA-256", content=sha)]))
    if not rows:
        raise ValueError("empty archive")
    subject = dict(type="file", name=name, hashes=[dict(alg="SHA-256", content=expected)],
                   properties=[dict(name="portfolio:component-resolution", value="UNKNOWN")])
    return dict(bomFormat="CycloneDX", specVersion="1.6", version=1,
                metadata=dict(timestamp=timestamp, component=subject), components=rows)


def verify(record, path):
    if not record.get("packages") or evaluate(record, load(POLICY / "license-compatibility.json")):
        raise ValueError("license gate")
    repo, rev = record["name"], record["commit"]
    tag, workflow, asset = (record[k] for k in ("tag", "workflow", "asset"))
    if (repo not in load(POLICY / "observation-scope.json")
            or not re.fullmatch(r"\.github/workflows/[\w.-]+\.ya?ml", workflow)
            or not re.fullmatch(r"v?\d[\w.+-]*", tag)
            or not re.fullmatch(r"[\w.-]+\.zip", asset)):
        raise ValueError("unreviewed subject")
    expected = record["sha256"]
    verify_source(repo, rev, record["sourceSha256"])
    url = f"https://github.com/styayur/{repo}/releases/download/{tag}/" + quote(asset)
    subprocess.run(["curl", "-q", "--proto", "=https", "--proto-redir", "=https", "-fsSL",
                    "--max-filesize", str(2**29), "--max-time", "180", "-o", str(path), url],
                   timeout=185, check=True)
    bom = bill(path, expected, asset, record["created"])
    actual = {x["name"]: x["hashes"][0]["content"] for x in bom["components"]}
    if (not actual.get("LICENSE") or actual != record["reviewedMembers"] or actual.get("LICENSE") != record["licenseSha256"]
            or actual.get("THIRD_PARTY_NOTICES.txt") != digest(notices(record["packages"], record["texts"]))):
        raise ValueError("unexpected member or notice")
    result = json.loads(subprocess.check_output([
        "gh", "attestation", "verify", str(path), "--repo", "styayur/" + repo,
        "--source-digest", rev, "--signer-workflow", f"styayur/{repo}/{workflow}",
        "--deny-self-hosted-runners", "--predicate-type", "https://slsa.dev/provenance/v1",
        "--format", "json"], timeout=120))
    if not any(s["name"] == asset and s["digest"]["sha256"] == expected
               for item in result for s in item["verificationResult"]["statement"]["subject"]):
        raise ValueError("signed subject")
    return dict(bom=bom, verification=result)


def security_job(record, api):
    """Require a named successful job on the exact release commit, including reruns."""
    repo, rev = "styayur/" + record["name"], record["commit"]
    job = record["securityJob"]
    if not re.fullmatch(r"[1-9][0-9]*", str(job["id"])) or not job["name"]:
        raise ValueError("security job")
    base = "repos/" + repo + "/actions/"
    data = api(base + "jobs/" + str(job["id"]))
    run = api(base + "runs/" + str(int(data["run_id"])))
    if (run["head_repository"]["full_name"] != repo or run["repository"]["full_name"] != repo
            or run["head_sha"] != rev or data["head_sha"] != rev
            or run["event"] not in {"push", "workflow_dispatch"}
            or run["path"] != job["workflow"] or not run["path"].startswith(".github/workflows/")
            or run["run_attempt"] != data["run_attempt"] or data["name"] != job["name"]
            or run["conclusion"] != "success" or data["conclusion"] != "success"
            or not any(step["name"] == job["step"] and step["conclusion"] == "success"
                       for step in data["steps"])):
        raise ValueError("security evidence")
    return dict(job=data["id"], run=run["id"], attempt=run["run_attempt"], commit=rev)


def consume():
    """Read a trusted review. Never run repository build or artifact code."""
    import os
    from release_watch import api
    root = Path.cwd().resolve()
    review = Path(os.environ["REVIEW"]).resolve(strict=True)
    if not review.is_relative_to(root) or review.suffix != ".json":
        raise ValueError("review location")
    record = load(review)
    name = record["name"]
    if (os.environ["GITHUB_REPOSITORY"] != "styayur/" + name
            or load(POLICY / "observation-scope.json").get(name) != int(os.environ["REPO_ID"])):
        raise ValueError("caller identity")
    job = security_job(record, api)
    with tempfile.TemporaryDirectory() as folder:
        receipt = verify(record, Path(folder) / "archive.zip")
    receipt["security"] = job
    with (Path(os.environ["RUNNER_TEMP"]) / "release-receipt.json").open("x", encoding="utf8") as out:
        json.dump(receipt, out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("review", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        print(json.dumps(verify(load(args.review), Path(folder) / "archive.zip")))
