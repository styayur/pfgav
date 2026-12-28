import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from verify_subjects import statement_matches, PREDICATE, verify


def test_signed_identity_and_run(tmp_path):
    row = json.loads((ROOT / "policy/signed-subjects.json").read_bytes())[0]
    subject = row["subjects"][0]
    repo = "https://github.com/styayur/" + row["repo"]
    ref = "refs/tags/" + row["tag"]
    github = dict(repository_id=str(row["repositoryId"]), repository_owner_id="324560549",
                  runner_environment="github-hosted", event_name="push")
    build = dict(buildType="https://actions.github.io/buildtypes/workflow/v1",
                 externalParameters=dict(workflow=dict(path=row["workflow"], ref=ref, repository=repo)),
                 internalParameters=dict(github=github),
                 resolvedDependencies=[dict(uri=f"git+{repo}@{ref}", digest=dict(gitCommit=row["commit"]))])
    run = dict(builder=dict(id=f"{repo}/{row['workflow']}@{ref}"),
               metadata=dict(invocationId=f"{repo}/actions/runs/{row['run']}/attempts/{row['attempt']}"))
    entry = dict(name=subject["name"], digest=dict(sha256=subject["sha256"]))
    data = dict(_type="https://in-toto.io/Statement/v1", predicateType=PREDICATE, subject=[entry],
                predicate=dict(buildDefinition=build, runDetails=run))
    assert statement_matches(row, subject, data)
    for change in (dict(attempt=2), dict(run=0), dict(commit="0"*40), dict(repositoryId=1),
                   dict(workflow="other.yml"), dict(tag="v0"), dict(repo="other")):
        assert not statement_matches({**row, **change}, subject, data)
    data["subject"].append(entry)
    assert not statement_matches(row, subject, data)
    file = tmp_path / "asset"
    file.write_bytes(b"wrong")
    with pytest.raises(ValueError, match="download identity"):
        verify(file, row, subject)
