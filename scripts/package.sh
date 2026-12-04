#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PKG_VERSION
PKG_VERSION=$(bash scripts/version.sh)
export SOURCE_DATE_EPOCH
SOURCE_DATE_EPOCH=${SOURCE_DATE_EPOCH:-$(git log -1 --format=%ct 2>/dev/null || echo 1700000000)}
test -s dist/syspulse
if command -v dpkg-deb >/dev/null 2>&1; then
  bash scripts/package-inner.sh
else
  # On a macOS self-hosted runner, package using Ubuntu's dpkg-deb.
  docker run --rm -i \
    --volume "$PWD:/src" --workdir /src \
    --env PKG_VERSION --env SOURCE_DATE_EPOCH \
    ubuntu:22.04 bash scripts/package-inner.sh
fi
python3 scripts/check_deb.py "dist/syspulse_${PKG_VERSION}_amd64.deb"
