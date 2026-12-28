import json
from pathlib import Path
import sys
import zipfile

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import producer as gate
from build_receipt import receipt


def bundle(tmp_path):
    root = tmp_path / "out"
    root.mkdir()
    with zipfile.ZipFile(root / "sdk.zip", "w") as archive:
        archive.writestr("LICENSE", "example")
    (root / "SUMS").write_text(gate.digest(root / "sdk.zip") + "  sdk.zip\n")
    return root


def test_closed_set(tmp_path):
    root = bundle(tmp_path)
    assert len(gate.gate(root, "SUMS", "candidate", None)) == 2
    (root / ".hidden").touch()
    with pytest.raises(ValueError):
        gate.subjects(root, "SUMS")
    (root / ".hidden").unlink()
    sums = root / "SUMS"
    sums.write_text(sums.read_text() * 2)
    with pytest.raises(ValueError, match="duplicate"):
        gate.subjects(root, "SUMS")
    sums.write_text(sums.read_text().splitlines()[0])
    (root / "sdk.zip").write_text("altered")
    with pytest.raises(ValueError, match="coverage"):
        gate.subjects(root, "SUMS")


def test_wrong_source_or_mutation(tmp_path, monkeypatch):
    root = bundle(tmp_path)
    record = dict(repo="test", tag="v1", commit="c")
    monkeypatch.setattr(gate, "api", lambda path: {"sha": "wrong"})
    with pytest.raises(ValueError, match="tag moved"):
        gate.gate(root, "SUMS", "preflight", record)
    monkeypatch.setattr(gate, "api", lambda path: {"sha": "c"})
    monkeypatch.setattr(gate, "verify", lambda *args: (root / "extra").write_text("abc"))
    with pytest.raises(ValueError, match="coverage"):
        gate.gate(root, "SUMS", "preflight", record)


def test_public_extra(tmp_path, monkeypatch):
    root = bundle(tmp_path)
    responses = iter([dict(sha="c"), dict(tag_name="v1", draft=False, id=1), []])
    monkeypatch.setattr(gate, "api", lambda path: next(responses))
    with pytest.raises(ValueError, match="assets differ"):
        gate.gate(root, "SUMS", "published", dict(repo="test", tag="v1", commit="c"))


def test_identity():
    env = dict(GITHUB_REPOSITORY="styayur/test", GITHUB_REPOSITORY_ID="9", GITHUB_REF="refs/tags/v1",
               GITHUB_REPOSITORY_OWNER_ID="324560549", GITHUB_SHA="a"*40, GITHUB_EVENT_NAME="push",
               GITHUB_WORKFLOW_REF="styayur/test/.github/workflows/build.yml@refs/tags/v1",
               GITHUB_RUN_ID="1", GITHUB_RUN_ATTEMPT="2")
    assert gate.identity(env, {"test": 9}, "build.yml")["tag"] == "v1"
    for k in ("REF", "WORKFLOW_REF", "EVENT_NAME", "REPOSITORY_OWNER_ID"):
        with pytest.raises(ValueError):
            gate.identity(env | {"GITHUB_" + k: "other"}, {"test": 9}, "build.yml")


def test_candidate_input_is_not_distribution(tmp_path):
    root = bundle(tmp_path)
    lock = tmp_path / "package-lock.json"
    lock.write_text(json.dumps(dict(packages={"node_modules/a": dict(version="1", dev=True)})))
    row = receipt(tmp_path, "out", lock.name, {})
    assert row["distributionComponents"] == "UNKNOWN"
    assert row["inputBom"]["components"][0]["name"] == "a"
    assert row["files"][1]["members"][0]["name"] == "LICENSE"
    with zipfile.ZipFile(root / "sdk.zip", "a") as archive:
        archive.writestr("license", "alternate")
    with pytest.raises(ValueError, match="duplicate"):
        receipt(tmp_path, "out", lock.name, {})
    with pytest.raises(ValueError):
        receipt(tmp_path, "out", "../lock", {})
