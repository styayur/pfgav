# SPDX-License-Identifier: AGPL-3.0-only
"""Build local PFGAV distributions from committed source. Never publish or create tags."""

from email.parser import BytesParser
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import tomllib
import zipfile

from producer import subjects

ROOT = Path(__file__).resolve().parents[1]
LICENSES = ("LICENSE", "LICENSE_POLICY.md", "LICENSES/MIT.txt",
            "LICENSES/AGPL-3.0-only.txt", "LICENSES/CC-BY-SA-4.0.txt")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def metadata(raw, project):
    msg = BytesParser().parsebytes(raw)
    require(msg["Name"] == "pfgav" and msg["Version"] == project["version"]
            and msg["License-Expression"] == project["license"]
            and not msg.get_all("Requires-Dist"), "unexpected distribution metadata")


def build(output):
    output = output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    require(not any(output.iterdir()), "use an empty output directory")
    commit = git("rev-parse", "HEAD").decode().strip()
    project = tomllib.loads(git("show", "HEAD:pyproject.toml").decode())["project"]
    version = project["version"]
    require(re.fullmatch(r"0\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)", version), "expected ZeroVer")
    require(f'__version__ = "{version}"' in git("show", "HEAD:pfgav/__init__.py").decode(),
            "runtime version mismatch")
    paths = git("ls-tree", "-r", "--name-only", "HEAD", "--", "pfgav", "docs/foundation", "docs/empiricism",
                *LICENSES, "pyproject.toml", "README.md", "README.zh-CN.md").decode().splitlines()
    require(set(LICENSES) <= set(paths), "missing license")
    # Stage only the exact Git blobs in the package allowlist. Untracked files,
    # audit snapshots, credentials and working-tree line endings stay out.
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder)
        blobs = {}
        for name in paths:
            dest = source / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            blobs[name] = git("show", f"{commit}:{name}")
            dest.write_bytes(blobs[name])
        # Platform/build suffixes vary. Pin and record the actual backend version.
        tool = subprocess.check_output(["uv", "--version"], text=True).strip().split()
        require(tool[:2] == ["uv", "0.13.13"], "wrong build tool")
        tool = " ".join(tool[:2])
        subprocess.run(["uv", "build", "--no-sources", "--out-dir", str(source / "dist")],
                       cwd=source, check=True)
        for artifact in (source / "dist").iterdir():
            if artifact.name.endswith((".whl", ".tar.gz")):
                shutil.copyfile(artifact, output / artifact.name)
    prefix = "pfgav-" + version
    wheel = output / (prefix + "-py3-none-any.whl")
    source_dist = output / (prefix + ".tar.gz")
    with zipfile.ZipFile(wheel) as z:
        info = prefix + ".dist-info/"
        metadata(z.read(info + "METADATA"), project)
        expected = {p: b for p, b in blobs.items() if p.startswith("pfgav/")}
        expected.update({info + "licenses/" + p: blobs[p] for p in LICENSES})
        members = [i.filename for i in z.infolist() if not i.is_dir()]
        extra = {info + k for k in ("WHEEL", "entry_points.txt", "METADATA", "RECORD")}
        require(set(members) == expected.keys() | extra and len(members) == len(set(members)),
                "unexpected wheel content")
        for p, data in expected.items():
            require(z.read(p) == data, "wheel mismatch " + p)
    with tarfile.open(source_dist) as tar:
        root = prefix + "/"
        metadata(tar.extractfile(root + "PKG-INFO").read(), project)
        entries = [m.name for m in tar if not m.isdir()]
        allowed = {root + p for p in [*blobs, "pyproject.toml.orig", "PKG-INFO"]}
        require(len(entries) == len(set(entries)) and set(entries) <= allowed, "unexpected sdist")
        for p, data in blobs.items():
            if p == "pyproject.toml" and root + p + ".orig" in entries:
                require(tomllib.loads(tar.extractfile(root + p).read().decode())["project"] == project,
                        "sdist project metadata changed")
                p += ".orig"
            require(tar.extractfile(root + p).read() == data, "sdist mismatch " + p)
    hashes = {p.name: sha256(p.read_bytes()).hexdigest() for p in (wheel, source_dist)}
    record = dict(source=project["urls"]["Source"], commit=commit, tag="v" + version,
                  tool=tool, command="python scripts/build_distribution.py OUTPUT",
                  builder=tomllib.loads(blobs["pyproject.toml"].decode())["build-system"],
                  subjects=hashes, license_files=LICENSES)
    manifest = output / "build.json"
    manifest.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8", newline="\n")
    hashes[manifest.name] = sha256(manifest.read_bytes()).hexdigest()
    (output / "SHA256SUMS.txt").write_text(
        "".join(f"{digest}  {name}\n" for name, digest in sorted(hashes.items())),
        encoding="ascii", newline="\n")
    return subjects(output, "SHA256SUMS.txt")


if __name__ == "__main__":
    print(json.dumps(build(Path(sys.argv[1])), indent=2))
