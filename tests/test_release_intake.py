import hashlib
from pathlib import Path
import sys
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from release_intake import intake
from trust_watch import pages


def test_delta_only():
    asset = dict(id=2, name="file", size=1, digest="sha256:" + hashlib.sha256(b"a").hexdigest(),
                 browser_download_url="https://github.com/styayur/test/releases/download/v1/file")
    releases = [dict(id=3, tag_name="v1", assets=[asset])]
    args = ("test", 1, releases, {"v1": "0"*40})
    change = dict(added=["a2"], changed=[])
    assert intake(*args, dict(added=[], changed=[]), None) == {}

    def save(url, path, size):
        path.write_bytes(b"a")
    assert intake(*args, change, save)["a2"]["decision"]["tier"] == "LEGACY"
    assert intake(*args, dict(added=[], changed=["a2"]), save)["a2"]["decision"]["status"] == "BLOCKED"
    with pytest.raises(ValueError):
        intake(*args, change, lambda url, path, size: path.write_bytes(b"b"))
    asset["browser_download_url"] = "https://example.org/"
    with pytest.raises(ValueError):
        intake(*args, change, save)


def test_faults():
    from subprocess import CompletedProcess, TimeoutExpired
    with patch("trust_watch.subprocess.run") as api, patch("trust_watch.time.sleep") as sleep:
        api.side_effect = [TimeoutExpired("gh", 90), CompletedProcess([], 1, b"", b"HTTP 403 rate limit"),
                           CompletedProcess([], 0, b"[[1]]")]
        assert pages("public") == [1]
        assert sleep.call_count == 2
        api.side_effect = None
        api.return_value = CompletedProcess([], 1, b"", b"HTTP 403")
        with pytest.raises(PermissionError):
            pages("public")
        api.return_value = CompletedProcess([], 0, b"[[1],[2]]")
        with pytest.raises(ValueError):
            pages("public")
