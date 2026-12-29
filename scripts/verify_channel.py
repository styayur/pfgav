# SPDX-License-Identifier: AGPL-3.0-only
"""Compare a complete release directory with independently rebuilt Python artifacts."""

import json
from pathlib import Path
import re
import sys
import tomllib

from producer import require, subjects


def verify(commit, release, rebuilt):
    require(re.fullmatch("[0-9a-f]{40}", commit), "invalid commit")
    project = tomllib.loads((Path(__file__).resolve().parents[1] / "pyproject.toml").read_text("utf-8"))
    prefix = "pfgav-" + project["project"]["version"]
    names = {prefix + "-py3-none-any.whl", prefix + ".tar.gz"}

    def read(folder):
        rows = subjects(folder, "SHA256SUMS.txt")
        require({r["name"] for r in rows} == names | {"build.json", "SHA256SUMS.txt"}, "subject drift")
        build = json.loads((folder / "build.json").read_bytes())
        hashes = {r["name"]: r["sha256"] for r in rows if r["name"] in names}
        require(build["commit"] == commit and build["tag"] == "v" + project["project"]["version"]
                and build["source"] == project["project"]["urls"]["Source"]
                and build["builder"] == project["build-system"] and build["subjects"] == hashes,
                "build identity mismatch")
        return hashes

    expected = read(rebuilt)
    require(read(release) == expected, "release and source disagree")
    for name in ("build.json", "SHA256SUMS.txt"):
        require((release / name).read_bytes() == (rebuilt / name).read_bytes(),
                "build receipt or manifest drift")
    return expected


if __name__ == "__main__":
    print(json.dumps(verify(sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]))))
