import hashlib
import lzma
import struct
import zlib
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import nsis_inventory as nsis


@pytest.mark.parametrize("value", ["../script", "x:y", r"a\..\c", "@list", "-x", "A?", "/abs",
                                   "a*", "dir/.", "x|y", "name.", "name ", "", "foo\x00"])
def test_reject_ambiguous_listing(value):
    with pytest.raises(ValueError):
        list(nsis.entries(f"Path = {value}\nSize = 1\nOffset = 0"))


@pytest.mark.parametrize("text", ["Path = x\nSize = \n", "Path = x\nPath = x\nSize = 1",
                                  "Path = a\nSize = 1\n\nPath = A\nSize = 1",
                                  "Path = x\nSize = 999999999", "Path = x\nSize = -1",
                                  "Path = x\nSize = 1\n\n"*130])
def test_reject_unbound_sizes_and_duplicates(text):
    with pytest.raises(ValueError):
        list(nsis.entries(text.replace("Path = ", "Offset = 0\nPath = ")))


def fixture(*items):
    payload = b"".join(struct.pack("<I", len(i)) + i for i in (b"header", *items))
    raw = lzma.compress(payload, format=lzma.FORMAT_RAW, filters=[
        dict(id=lzma.FILTER_LZMA1, dict_size=8192, lc=3, lp=0, pb=2)])
    data = struct.pack("<I16sIIBI", 0, nsis.SIGNATURE, 6, len(raw)+37, 93, 8192) + raw
    return bytes(512) + data + struct.pack("<I", zlib.crc32(data))


def test_solid_inventory():
    original = fixture(b"a", b"bc", b"def")
    records = nsis.blocks(original)
    assert list(records) == [0, 5, 11]
    assert nsis.reconcile(records, {0: (*records[0], 7), 11: (*records[11], 3)}) == {5: records[5]}
    with pytest.raises(ValueError, match="unexplained"):
        nsis.reconcile(records, {0: (*records[0], 8), 11: (*records[11], 3)})
    with pytest.raises(ValueError, match="digest"):
        nsis.reconcile(records, {0: (1, "x", 1)})
    for data in [original[:511], original[:-1], original[:-4]+bytes(4), bytes(1024)]:
        with pytest.raises(ValueError):
            nsis.blocks(data)


def test_payload_binding_and_fallback(tmp_path, monkeypatch):
    installer = tmp_path / "candidate"
    installer.write_bytes(fixture(b"MIT", b"stub"))
    required = {"licenses/COPYING": hashlib.sha256(b"MIT").hexdigest()}
    args = (installer, installer, "windows.exe", nsis.digest(installer))
    size = 3

    def fake(tool, cmd, limit):
        assert "--" in cmd and "-spd" in cmd and "-tNsis" in cmd
        if cmd[0] == "l":
            return (f"Path = licenses\\COPYING\r\nSize = {size}\r\nOffset = 0\r\n\r\n"
                    "Path = uninstall.exe\r\nSize = \r\nOffset = 7\r\n").encode()
        assert "-so" in cmd
        return b"MIT" if cmd[-1] == "licenses\\COPYING" else b"stub"

    monkeypatch.setattr(nsis, "read", fake)
    bom = nsis.inspect(*args, required)
    assert bom["metadata"]["component"]["hashes"][0]["content"] == args[3]
    assert bom["components"][0]["hashes"][0]["content"] == required["licenses/COPYING"]
    assert bom["components"][1]["properties"][0]["value"] == "7"
    with pytest.raises(ValueError, match="required payload"):
        nsis.inspect(*args, {"missing": "0"*64})
    with pytest.raises(ValueError, match="required payload"):
        nsis.inspect(*args, {"licenses/COPYING": "0"*64})
    size = 8
    with pytest.raises(ValueError, match="unexplained"):
        nsis.inspect(*args, required)
    installer.write_bytes(b"replaced")
    with pytest.raises(ValueError, match="installer bytes"):
        nsis.inspect(*args, required)
