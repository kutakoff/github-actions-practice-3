#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
bash scripts/version.sh >/dev/null
mkdir -p dist
CGO_ENABLED=0 GOOS=linux GOARCH=amd64 \
  go build -trimpath -ldflags='-s -w -buildid=' -o dist/syspulse .
file dist/syspulse
go version -m dist/syspulse
