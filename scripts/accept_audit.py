"""Read back a completed main audit using the existing GitHub CLI login."""
import argparse
import json
from pathlib import Path

from audit_portfolio import gh_json
from autonomy import finalize
from closure import dimensions
from incremental import CENTRAL, verified_archive


def accept(run_id):
    base = f"repos/{CENTRAL}"
    path = f"{base}/actions/runs/{run_id}"
    run = gh_json([path])
    if (run.get("id") != run_id or run.get("conclusion") != "success"
            or run.get("path") != ".github/workflows/portfolio-audit.yml"
            or run.get("event") not in {"schedule", "workflow_dispatch"}
            or run.get("head_branch") != "main" or run["head_repository"]["full_name"] != CENTRAL):
        raise ValueError("Expected a successful main audit")
    name = f"portfolio-audit-{run_id}-{run['run_attempt']}"
    artifact, = [a for a in gh_json([path + "/artifacts"])["artifacts"]
                 if not a["expired"] and a["name"] == name]
    with verified_archive(artifact) as archive:
        inventory = json.loads(archive.read("portfolio-inventory.json"))
        rows = json.loads(archive.read("automation-health.json"))
        summary = json.loads(archive.read("autonomy.json"))
        scope = json.loads((Path(__file__).resolve().parents[1] / "policy/observation-scope.json").read_text())
        ids = [r["repository_id"] for r in inventory["repositories"]]
        if (inventory["status"] != "COMPLETE" or sorted(ids) != sorted(scope.values())
                or not rows or any(r["repository_id"] not in ids or not r["workflow_id"] for r in rows)
                or len({(r["repository_id"], r["workflow_id"]) for r in rows}) != len(rows)
                or sum(summary["changes"].values()) != len(rows)):
            raise ValueError("Incomplete or mismatched audit")
    head = gh_json([base + "/branches/main"])["commit"]["sha"]
    verified = finalize(run, summary, head, artifact)
    return dict(verified, dimensions=dimensions(rows, inventory["repositories"], verified),
                sha=head, artifact_id=artifact["id"],
                digest=artifact["digest"], repositories=len(ids), workflows=len(rows))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id", type=int)
    print(json.dumps(accept(parser.parse_args().run_id), indent=2))
