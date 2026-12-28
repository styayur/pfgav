import hashlib
import io
import json
from pathlib import Path
import sys
import tarfile
import zipfile

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "actions/distribution-inventory"))
import inventory


def test_cross_stack_inventory(tmp_path):
    tmp_path = tmp_path.resolve()
    a = tmp_path / "agent.zip"
    b = tmp_path / "sdk.tgz"
    with zipfile.ZipFile(a, "w") as z:
        z.writestr("binary", b"abc")
        z.writestr("LICENSE", b"notice")
    with tarfile.open(b, "w:gz") as t:
        member = tarfile.TarInfo("./package/index.js")
        member.size = 3
        t.addfile(member, io.BytesIO(b"abc"))
    rows = inventory.collect(tmp_path, "*.zip\n*.tgz", {"SHA": "a"*40})
    root = tmp_path / "distribution-inventory"
    manifest = json.loads((root / "manifest.json").read_bytes())
    assert manifest["packages"] == rows and manifest["build"]["SHA"] == "a"*40
    assert [row["files"] for row in rows] == [2, 1]
    for package, record in zip([a, b], rows):
        document = (root / record["inventory"]).read_bytes()
        assert hashlib.sha256(document).hexdigest() == record["inventorySha256"]
        assert hashlib.sha256(package.read_bytes()).hexdigest() == record["sha256"]
        entry = json.loads(document)["components"][-1]
        assert entry["hashes"][0]["content"] == hashlib.sha256(b"abc").hexdigest()
    with pytest.raises(FileExistsError):
        inventory.collect(tmp_path, "*.zip", {})


@pytest.mark.parametrize("pattern", ["", "*.exe", "../test", "/*", "a.zip\na.*"])
def test_package_selection(tmp_path, pattern):
    (tmp_path / "a.zip").touch()
    with pytest.raises(ValueError):
        inventory.collect(tmp_path.resolve(), pattern, {})


@pytest.mark.parametrize("paths", [["a", "A"], ["../danger"], ["/absolute"], [], ["C:bad"]])
def test_unsafe_members(tmp_path, paths):
    path = tmp_path / "test.zip"
    with zipfile.ZipFile(path, "w") as z:
        for name in paths:
            z.writestr(name, b"")
    with pytest.raises(ValueError):
        inventory.inventory(path)


def test_tar_link(tmp_path):
    path = tmp_path / "test.tar.gz"
    with tarfile.open(path, "w:gz") as t:
        member = tarfile.TarInfo("link")
        member.type = tarfile.SYMTYPE
        member.linkname = "a"
        t.addfile(member)
    with pytest.raises(ValueError):
        inventory.inventory(path)


def test_inventory_budget(tmp_path, monkeypatch):
    path = tmp_path / "test.jar"
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr("a", b"x"*10000)
    monkeypatch.setattr(inventory, "MAX_BYTES", 512)
    with pytest.raises(ValueError):
        inventory.inventory(path)

def test_backslash_in_central_directory(tmp_path):
    path = tmp_path / "test.zip"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("a/b", b"xyz")
    path.write_bytes(path.read_bytes().replace(b"a/b", b"a\\b"))
    with pytest.raises(ValueError):
        inventory.inventory(path)
