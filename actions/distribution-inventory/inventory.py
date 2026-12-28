"""Record tested package bytes without extracting or executing members."""
from hashlib import sha256
import json
import os
from pathlib import Path
import stat
import tarfile
import zipfile

MAX_BYTES = 1024**3
MAX_FILES = 50000


def digest(stream, size):
    value = sha256()
    remaining = size
    while block := stream.read(1024**2):
        remaining -= len(block)
        if remaining < 0:
            raise ValueError("oversized member")
        value.update(block)
    if remaining:
        raise ValueError("truncated member")
    return value.hexdigest()


def checked(name):
    if ("\\" in name or ":" in name or any(ord(c) < 32 for c in name)
            or any(part in ("", ".", "..") for part in name.split("/"))):
        raise ValueError("unsafe path")
    return name


def component(name, checksum):
    return {"type": "file", "name": name, "hashes": [{"alg": "SHA-256", "content": checksum}]}


def inventory(path):
    members = []
    names = set()
    remaining = MAX_BYTES

    def register(name, size):
        nonlocal remaining
        key = checked(name).casefold()
        if key in names or len(names) >= MAX_FILES or not 0 <= size <= remaining:
            raise ValueError("duplicate name or inventory limit exceeded")
        names.add(key)
        remaining -= size

    if not 0 < path.stat().st_size <= MAX_BYTES:
        raise ValueError("invalid package size")
    with path.open("rb") as stream:
        checksum = digest(stream, path.stat().st_size)
        stream.seek(0)
        if path.name.lower().endswith((".zip", ".jar", ".apk", ".whl", ".xpi")):
            with zipfile.ZipFile(stream) as z:
                for item in z.infolist():
                    if item.orig_filename != item.filename or stat.S_ISLNK(item.external_attr >> 16):
                        raise ValueError("unsupported ZIP member")
                    register(item.filename.removesuffix("/"), item.file_size)
                    if item.is_dir():
                        if item.file_size:
                            raise ValueError("nonempty directory")
                        continue
                    with z.open(item) as f:
                        members.append(component(item.filename, digest(f, item.file_size)))
        elif path.name.endswith((".tar.gz", ".tgz", ".crate")):
            with tarfile.open(fileobj=stream, mode="r|gz") as t:
                for item in t:
                    if item.isdir() and item.name == ".":
                        continue
                    name = item.name.removeprefix("./")
                    register(name, item.size)
                    if item.isdir():
                        continue
                    if not item.isfile() or item.issparse():
                        raise ValueError("unsupported tar member")
                    with t.extractfile(item) as f:
                        members.append(component(name, digest(f, item.size)))
        else:
            raise ValueError("unsupported archive format")
        stream.seek(0)
        if checksum != digest(stream, path.stat().st_size):
            raise ValueError("package changed")
    if not members:
        raise ValueError("empty archive")
    return dict(bomFormat="CycloneDX", specVersion="1.6", version=1,
                metadata=dict(component=component(path.name, checksum)),
                components=sorted(members, key=lambda row: row["name"]))


def write(path, data):
    path.write_bytes((json.dumps(data, sort_keys=True, separators=(",", ":")) + "\n").encode())


def collect(workspace, patterns, identity):
    packages = {}
    for pattern in patterns.splitlines():
        if not pattern.strip():
            continue
        matches = sorted(workspace.glob(checked(pattern.strip())))
        if not matches:
            raise ValueError("missing package")
        for path in matches:
            if (not path.is_file() or path.resolve() != path or path.name.casefold() in packages
                    or not path.resolve().is_relative_to(workspace)):
                raise ValueError("ambiguous package selection")
            checked(path.name)
            packages[path.name.casefold()] = path
    if not 1 <= len(packages) <= 50:
        raise ValueError("invalid package count")
    output = workspace / "distribution-inventory"
    output.mkdir()
    records = []
    for path in packages.values():
        bom = inventory(path)
        document = output / (path.name + ".cdx.json")
        write(document, bom)
        records.append(dict(path=path.relative_to(workspace).as_posix(),
                            sha256=bom["metadata"]["component"]["hashes"][0]["content"],
                            inventory=document.name, inventorySha256=sha256(document.read_bytes()).hexdigest(),
                            files=len(bom["components"])))
    write(output / "manifest.json", dict(version=1, build=identity, packages=records,
                                         scope="candidate-file-inventory"))
    return records


if __name__ == "__main__":
    env = os.environ
    context = {k: env["GITHUB_" + k] for k in
               ("REPOSITORY_ID", "SHA", "REF", "WORKFLOW_REF", "RUN_ID", "RUN_ATTEMPT", "EVENT_NAME")}
    print(len(collect(Path(env["GITHUB_WORKSPACE"]).resolve(), env["PACKAGE_PATTERNS"], context)),
          "candidate packages indexed")
