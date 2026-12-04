"""Check Nexus metadata against the actual uploaded Debian archive."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

deb = Path(sys.argv[1])
version = subprocess.check_output(["bash", "scripts/version.sh"], text=True).strip()
digest = hashlib.sha256(deb.read_bytes()).hexdigest()
matched = None
for paragraph in Path("dist/Packages").read_text().split("\n\n"):
    fields = dict(line.split(": ", 1) for line in paragraph.splitlines()
                  if ": " in line and not line.startswith(" "))
    if (fields.get("Package"), fields.get("Version"), fields.get("Architecture")) == (
            "syspulse", version, "amd64") and fields.get("SHA256") == digest:
        matched = fields
        break
if matched is None:
    raise SystemExit("Nexus Packages does not contain the expected version and SHA256")
if not Path("dist/InRelease").read_text().startswith("-----BEGIN PGP SIGNED MESSAGE-----"):
    raise SystemExit("Nexus did not return a signed InRelease")
result = {"package": "syspulse", "version": version, "architecture": "amd64",
          "sha256": digest, "filename": matched["Filename"],
          "metadata": "InRelease and Packages downloaded from Nexus"}
Path("dist/publish.json").write_text(json.dumps(result, indent=2) + "\n")
print("Published syspulse " + version + "; Nexus metadata and SHA256 match")
