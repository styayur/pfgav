"""Inspect a reviewed NSIS download without launching it or writing its members."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import threading

from nsis_solid import SIGNATURE, blocks, reconcile

MIB = 1024 * 1024


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(tool, args, limit):
    """Bound stdout, discard diagnostics with local paths, never invoke a shell."""
    with subprocess.Popen([str(tool), *args], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL) as job:
        deadline = threading.Timer(120, job.kill)
        deadline.start()
        try:
            data = job.stdout.read(limit + 1)
            if len(data) > limit:
                raise ValueError("NSIS output limit")
            if job.wait() != 0:
                raise ValueError("NSIS inspection failed")
            return data
        finally:
            deadline.cancel()
            if job.poll() is None:
                job.kill()


def entries(text):
    seen = set()
    blocks = text.replace("\r\n", "\n").strip("\n").split("\n\n")
    if not 1 <= len(blocks) <= 128:
        raise ValueError("NSIS entry limit")
    for block in blocks:
        fields = {}
        for line in block.splitlines():
            key, sep, value = line.partition(" = ")
            if not sep or key in fields:
                raise ValueError("invalid listing")
            fields[key] = value
        name = fields.get("Path", "").replace("\\", "/")
        if (name.startswith(("-", "@")) or re.search(r'[:*?"<>|\x00-\x1f]', name)
                or any(part in ("", ".", "..") or part.endswith((" ", ".")) for part in name.split("/"))
                or name.casefold() in seen):
            raise ValueError("ambiguous NSIS member")
        seen.add(name.casefold())
        offset = fields.get("Offset", "")
        if not offset.isdecimal():
            raise ValueError("missing NSIS offset")
        size = fields.get("Size")
        if size == "" and name.casefold() == "uninstall.exe":
            yield fields["Path"], name, None, int(offset)
        elif size and size.isdecimal() and int(size) <= 256 * MIB:
            yield fields["Path"], name, int(size), int(offset)
        else:
            raise ValueError("unsupported NSIS member size")


def component(name, sha256):
    return {"type": "file", "name": name, "hashes": [{"alg": "SHA-256", "content": sha256}]}


def observe(tool, path, filename, sha256, required):
    tool = tool.resolve(strict=True)
    path = path.resolve(strict=True)
    if not re.fullmatch(r"[\w .+-]+\.exe", filename, re.I):
        raise ValueError("invalid installer name")
    if path.stat().st_size > 512 * MIB or digest(path) != sha256:
        raise ValueError("unexpected installer bytes")
    args = ["-tNsis", "-sccUTF-8", "-spd", "--", str(path)]
    listing = read(tool, ["l", "-slt", "-ba", *args], MIB).decode("utf-8")
    members = list(entries(listing))
    if sum(16 * MIB if size is None else size for _, _, size, _ in members) > 512 * MIB:
        raise ValueError("NSIS total size")
    files = []
    discrepancies = []
    found = {}
    named = {}
    uninstaller = None
    for original, name, size, offset in members:
        if name.casefold().startswith("@unlisted/"):
            raise ValueError("duplicate NSIS offset or reserved path")
        data = read(tool, ["x", "-so", "-bd", *args, original], 16 * MIB if size is None else size)
        if not data and size != 0:
            raise ValueError("missing NSIS member")
        if size is not None and len(data) != size:
            discrepancies.append(dict(name=name, listed=size, observed=len(data)))
        found[name] = hashlib.sha256(data).hexdigest()
        row = component(name, found[name])
        binding = (len(data), found[name], size)
        if offset in named and named[offset] != binding:
            raise ValueError("conflicting NSIS offset")
        named[offset] = binding
        if size is None:
            uninstaller = (offset, data, row)
        row["properties"] = [{"name": "nsis:offset", "value": str(offset)},
                             {"name": "nsis:bytes", "value": str(len(data))}]
        if size is not None:
            row["properties"].append({"name": "nsis:listed-size", "value": str(size)})
        files.append(row)
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != sha256:
        raise ValueError("installer changed during inspection")
    if any(not re.fullmatch("[a-f0-9]{64}", value) or found.get(key) != value
           for key, value in required.items()):
        raise ValueError("missing or different required payload")
    records = blocks(raw)
    # Some installers store the uninstaller as two records. The archive reader
    # supplies a reconstructed stub. Account for both raw records separately.
    if uninstaller:
        offset, data, row = uninstaller
        if offset in records and records[offset] != named[offset][:2]:
            body = offset + 4 + records[offset][0]
            stub = raw.find(SIGNATURE) - 4
            if (body != max(records) or body in named or len(data) <= stub or
                    records[body] != (len(data)-stub, hashlib.sha256(data[stub:]).hexdigest())):
                raise ValueError("unbound NSIS uninstaller body")
            row["properties"].append({"name": "nsis:origin", "value": "reader-reconstructed-stub"})
            del named[offset]
    unlisted = reconcile(records, named)
    for offset, (size, checksum) in unlisted.items():
        row = component(f"@unlisted/{offset}", checksum)
        row["properties"] = [{"name": "nsis:offset", "value": str(offset)},
                             {"name": "nsis:bytes", "value": str(size)},
                             {"name": "nsis:origin", "value": "unlisted-record"}]
        files.append(row)
    bom = dict(bomFormat="CycloneDX", specVersion="1.6", version=1,
               metadata={"component": component(filename, sha256)},
               components=sorted(files, key=lambda row: row["name"]),
               compositions=[{"aggregate": "incomplete"}])
    return bom, discrepancies


def inspect(tool, path, filename, sha256, required):
    bom, discrepancies = observe(tool, path, filename, sha256, required)
    if discrepancies or any(x["name"].startswith("@unlisted/") for x in bom["components"]):
        raise ValueError("NSIS listing requires review")
    return bom


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("installer", type=Path)
    parser.add_argument("--name", required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--tool", required=True, type=Path)
    parser.add_argument("--required", type=Path, help="Reviewed JSON map of payload paths to SHA-256")
    parser.add_argument("--observation", action="store_true",
                        help="Emit an incomplete inventory for review, including unnamed records")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    required = json.loads(args.required.read_bytes()) if args.required else {}
    if not isinstance(required, dict) or (args.required and not required):
        raise ValueError("expected nonempty requirements")
    if args.observation:
        bom, _ = observe(args.tool, args.installer, args.name, args.sha256, required)
    else:
        bom = inspect(args.tool, args.installer, args.name, args.sha256, required)
    with args.output.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(bom, f, sort_keys=True, indent=2)


if __name__ == "__main__":
    main()
