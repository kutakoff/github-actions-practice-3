"""Validate Debian ar/tar structure, metadata and the static amd64 ELF payload."""
import hashlib
import io
import json
from pathlib import Path
import struct
import subprocess
import sys
import tarfile


def read_ar(data):
    if not data.startswith(b"!<arch>\n"):
        raise ValueError("Not an ar archive")
    offset, result = 8, {}
    while offset < len(data):
        header = data[offset:offset + 60]
        if len(header) != 60 or header[58:] != b"`\n":
            raise ValueError("Invalid ar member header")
        name = header[:16].decode().strip().rstrip("/")
        size = int(header[48:58].decode().strip())
        value = data[offset + 60:offset + 60 + size]
        if len(value) != size or name in result:
            raise ValueError("Truncated or duplicate ar member")
        result[name] = value
        offset += 60 + size + size % 2
    if offset != len(data):
        raise ValueError("Trailing ar data")
    return result


def check_elf(blob):
    if blob[:7] != b"\x7fELF\x02\x01\x01" or struct.unpack_from("<H", blob, 18)[0] != 62:
        raise ValueError("Payload must be Linux amd64 ELF64")
    phoff = struct.unpack_from("<Q", blob, 32)[0]
    phsize, phcount = struct.unpack_from("<HH", blob, 54)
    for index in range(phcount):
        if struct.unpack_from("<I", blob, phoff + index * phsize)[0] == 3:
            raise ValueError("Payload has a dynamic interpreter (PT_INTERP)")


def inspect_deb(path, project):
    members = read_ar(path.read_bytes())
    if members.get("debian-binary") != b"2.0\n":
        raise ValueError("Invalid Debian binary version")
    control_name = next(name for name in members if name.startswith("control.tar"))
    data_name = next(name for name in members if name.startswith("data.tar"))
    with tarfile.open(fileobj=io.BytesIO(members[control_name]), mode="r:*") as archive:
        entries = {item.name.removeprefix("./"): item for item in archive.getmembers()}
        control = archive.extractfile(entries["control"]).read().decode()
        md5sums = archive.extractfile(entries["md5sums"]).read().decode()
        if entries["control"].mode != 0o644:
            raise ValueError("Incorrect control permissions")
    fields = dict(line.split(": ", 1) for line in control.splitlines()
                  if ": " in line and not line.startswith(" "))
    version = subprocess.check_output(["bash", str(project / "scripts/version.sh")], text=True).strip()
    if (fields["Package"], fields["Version"], fields["Architecture"]) != ("syspulse", version, "amd64"):
        raise ValueError("Control does not match main.go or target architecture")
    with tarfile.open(fileobj=io.BytesIO(members[data_name]), mode="r:*") as archive:
        items = archive.getmembers()
        files = [item for item in items if item.isfile()]
        if len(files) != 1 or files[0].name.removeprefix("./") != "usr/bin/syspulse":
            raise ValueError("Unexpected payload paths")
        item = files[0]
        if item.mode != 0o755 or any(entry.uid != 0 or entry.gid != 0 for entry in items):
            raise ValueError("Incorrect payload permissions or ownership")
        binary = archive.extractfile(item).read()
    if binary != (project / "dist/syspulse").read_bytes():
        raise ValueError("Packaged binary differs from the build output")
    if md5sums.strip() != hashlib.md5(binary).hexdigest() + "  usr/bin/syspulse":
        raise ValueError("Incorrect DEBIAN/md5sums")
    check_elf(binary)
    return {"package": fields["Package"], "version": version, "architecture": "amd64",
            "binary": "/usr/bin/syspulse", "mode": "0755", "owner": "0:0",
            "elf": "ELF64 x86-64, no PT_INTERP", "binary_size": len(binary),
            "deb_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "binary_sha256": hashlib.sha256(binary).hexdigest()}


if __name__ == "__main__":
    project = Path(__file__).resolve().parent.parent
    result = inspect_deb(Path(sys.argv[1]), project)
    print(json.dumps(result, indent=2))
