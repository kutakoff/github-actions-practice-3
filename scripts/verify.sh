#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
: "${NEXUS_USER:?NEXUS_USER is required}"
: "${NEXUS_PASSWORD:?NEXUS_PASSWORD is required}"
export PKG_VERSION BINARY_SHA256 VERIFY_NEXUS_HOST APT_DIST APT_COMPONENT
PKG_VERSION=$(bash scripts/version.sh)
BINARY_SHA256=$(python3 -c 'import hashlib; print(hashlib.sha256(open("dist/syspulse", "rb").read()).hexdigest())')
VERIFY_NEXUS_HOST=${VERIFY_NEXUS_HOST:-nexus}
APT_DIST=${APT_DIST:-stable}
APT_COMPONENT=${APT_COMPONENT:-main}
test -s config/nexus-public.asc
docker network inspect "${VERIFY_NETWORK:-devops5}" >/dev/null

# No .deb or build directory is mounted: apt must download the package from Nexus.
docker run --rm -i --platform linux/amd64 \
  --network "${VERIFY_NETWORK:-devops5}" \
  --env NEXUS_USER --env NEXUS_PASSWORD \
  --env VERIFY_NEXUS_HOST --env PKG_VERSION --env BINARY_SHA256 \
  --env APT_DIST --env APT_COMPONENT \
  --volume "$PWD/config/nexus-public.asc:/usr/share/keyrings/syspulse-archive-keyring.asc:ro" \
  ubuntu:22.04 bash -s < scripts/verify-container.sh | tee dist/verify.log
