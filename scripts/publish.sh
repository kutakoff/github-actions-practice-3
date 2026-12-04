#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
: "${NEXUS_HOST:?Set NEXUS_HOST in GitHub Secrets}"
: "${NEXUS_USER:?Set NEXUS_USER in GitHub Secrets}"
: "${NEXUS_PASSWORD:?Set NEXUS_PASSWORD in GitHub Secrets}"
version=$(bash scripts/version.sh)
deb="dist/syspulse_${version}_amd64.deb"
test -s "$deb"
apt_dist=${APT_DIST:-stable}
base="http://${NEXUS_HOST}:8081/repository/syspulse"

# Nexus APT deploy accepts POST to the repository root, not PUT to a guessed path.
curl --fail --silent --show-error --retry 4 --retry-all-errors \
  --connect-timeout 10 --max-time 120 \
  --user "${NEXUS_USER}:${NEXUS_PASSWORD}" \
  --header 'Content-Type: multipart/form-data' \
  --data-binary "@$deb" "${base}/" >/dev/null

for item in InRelease main/binary-amd64/Packages; do
  curl --fail --silent --show-error --retry 5 --retry-all-errors \
    --connect-timeout 10 --max-time 60 \
    --user "${NEXUS_USER}:${NEXUS_PASSWORD}" \
    "${base}/dists/${apt_dist}/${item}" --output "dist/${item##*/}"
done
python3 scripts/check_publication.py "$deb"
