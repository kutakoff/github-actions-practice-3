"""Offline fallback for the supplied archive; CI uses scripts/package.sh and dpkg-deb.

This writes standard Debian ar + gzip-compressed tar members using Python's stdlib.
It does not run dpkg-deb and does not prove installation through apt.
"""
import gzip
import hashlib
import io
import os
from pathlib import Path
import subprocess
import tarfile

project = Path(__file__).resolve().parent.parent
version = subprocess.check_output(["bash", str(project / "scripts/version.sh")], text=True).strip()
epoch = int(os.environ.get("SOURCE_DATE_EPOCH", "1700000000"))
binary = (project / "dist/syspulse").read_bytes()
control = (project / "packaging/control.in").read_text().replace("@VERSION@", version).encode()
md5sums = (hashlib.md5(binary).hexdigest() + "  usr/bin/syspulse\n").encode()


def tar_gz(entries):
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w", format=tarfile.USTAR_FORMAT) as archive:
        for name, mode, content in entries:
            item = tarfile.TarInfo(name)
            item.mode, item.uid, item.gid, item.mtime = mode, 0, 0, epoch
            item.uname = item.gname = "root"
            if content is None:
                item.type = tarfile.DIRTYPE
                archive.addfile(item)
            else:
                item.size = len(content)
                archive.addfile(item, io.BytesIO(content))
    return gzip.compress(raw.getvalue(), compresslevel=9, mtime=epoch)


def ar_member(name, content):
    header = (f"{name + '/':<16}{epoch:<12}{0:<6}{0:<6}{'100644':<8}{len(content):<10}`\n").encode()
    if len(header) != 60:
        raise ValueError("Invalid ar header length")
    return header + content + (b"\n" if len(content) % 2 else b"")


control_tar = tar_gz([("./control", 0o644, control), ("./md5sums", 0o644, md5sums)])
data_tar = tar_gz([(".", 0o755, None), ("./usr", 0o755, None),
                   ("./usr/bin", 0o755, None), ("./usr/bin/syspulse", 0o755, binary)])
data = b"!<arch>\n" + b"".join(ar_member(name, content) for name, content in [
    ("debian-binary", b"2.0\n"), ("control.tar.gz", control_tar), ("data.tar.gz", data_tar)])
output = project / "dist" / ("syspulse_" + version + "_amd64.deb")
output.write_bytes(data)
Path(str(output) + ".sha256").write_text(hashlib.sha256(data).hexdigest() + "  " + output.name + "\n")
print("Portable Debian archive created with Python tar/ar, not dpkg-deb: " + output.name)
