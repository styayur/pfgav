"""Reuse immutable public file metadata from a successful main audit only."""
import hashlib
import io
import json
import os
import re
import subprocess
from zipfile import ZipFile, BadZipFile

from operations import POLICY

CENTRAL = "styayur/portfolio-governance"
LIMIT = POLICY["audit_artifact_bytes"]


def binding(repo, paths):
    # Only a fingerprint, never a raw HEAD, path, document or branch.
    return hashlib.sha256(json.dumps([
        1, list(paths), repo["id"], repo["default_branch"], repo["default_branch_sha"],
        sorted((w["id"], w["path"]) for w in repo["workflows"]),
    ], sort_keys=True).encode()).hexdigest()


def checkpoint(repo, paths, sources):
    docs = []
    for path in paths:
        data = repo["files"].get(path, {})
        if data.get("status") == "absent":
            docs.append(None)
        elif (data.get("type") == "file" and re.fullmatch("[a-f0-9]{40}", data.get("sha") or "")
              and type(data.get("size")) is int and data["size"] >= 0):
            docs.append([data["sha"], data["size"]])
        else:
            return None
    absent = [w["id"] for w in repo["workflows"] if
              sources.get(w["path"], {}).get("status") == "ABSENT" and
              sources[w["path"]].get("commit_sha") == repo["default_branch_sha"]]
    return {"key": binding(repo, paths), "documents": docs, "absent": absent}


def restore(previous, repo, paths):
    saved = previous.get(str(repo["id"])) or {}
    if not repo["default_branch_sha"] or saved.get("key") != binding(repo, paths):
        return {}, set()
    if len(saved["documents"]) != len(paths):
        raise ValueError("Invalid document inventory")
    docs = {}
    for path, item in zip(paths, saved["documents"]):
        if item is None:
            docs[path] = dict(_error="Absent at immutable revision", _category="NOT_FOUND",
                              _status=1, _http_status=404)
        elif (type(item) is list and len(item) == 2 and isinstance(item[0], str)
              and re.fullmatch("[a-f0-9]{40}", item[0]) and type(item[1]) is int and item[1] >= 0):
            docs[path] = dict(sha=item[0], size=item[1], type="file")
        else:
            raise ValueError("Invalid document metadata")
    absent = set(saved["absent"])
    if not absent <= {w["id"] for w in repo["workflows"]}:
        raise ValueError("Unexpected workflow identity")
    return docs, absent


def verified_archive(artifact):
    base = f"repos/{CENTRAL}/actions"
    aid = artifact["id"]
    if type(aid) is not int or not 0 < artifact["size_in_bytes"] <= LIMIT:
        raise ValueError("Invalid audit artifact")
    blob = subprocess.check_output(["gh", "api", f"{base}/artifacts/{aid}/zip"],
                                   stderr=subprocess.DEVNULL, timeout=60)
    if (len(blob) != artifact["size_in_bytes"] or
            "sha256:" + hashlib.sha256(blob).hexdigest() != artifact["digest"]):
        raise ValueError("Audit artifact mismatch")
    archive = ZipFile(io.BytesIO(blob))
    if sum(f.file_size for f in archive.infolist()) > LIMIT:
        archive.close()
        raise ValueError("Oversize checkpoint")
    return archive


def previous_audit(read):
    """No cache dependency. An unusable checkpoint forces fresh collection."""
    if os.getenv("GITHUB_REPOSITORY") != CENTRAL or os.getenv("GITHUB_REF") != "refs/heads/main":
        return {}
    base = f"repos/{CENTRAL}/actions"
    try:
        runs = read([f"{base}/workflows/portfolio-audit.yml/runs?branch=main&status=success&per_page=10"])
        run = next((r for r in runs["workflow_runs"] if
                    r["event"] in ("schedule", "workflow_dispatch") and r["head_branch"] == "main"
                    and r["conclusion"] == "success" and r["head_repository"]["full_name"] == CENTRAL
                    and r["path"] == ".github/workflows/portfolio-audit.yml"), None)
        if not run:
            return {}
        rid = run["id"]
        artifacts = read([f"{base}/runs/{rid}/artifacts"])["artifacts"]
        name = f"portfolio-audit-{rid}-{run['run_attempt']}"
        matches = [a for a in artifacts if not a["expired"] and a["name"] == name]
        if not matches:
            return {}
        artifact, = matches
        with verified_archive(artifact) as archive:
            if "checkpoint.json" not in archive.namelist():
                return {}
            saved = json.loads(archive.read("checkpoint.json"))
            rows = json.loads(archive.read("automation-health.json"))
            if type(saved) is not dict or type(rows) is not list:
                raise ValueError("Invalid audit snapshot")
            return dict(run=rid, files=saved, rows=rows)
    except (KeyError, ValueError, TypeError, OSError, BadZipFile, subprocess.SubprocessError):
        print("::warning::Prior audit unavailable or invalid. Collecting fresh evidence.")
        return {}
