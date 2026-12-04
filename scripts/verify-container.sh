#!/usr/bin/env bash
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
if dpkg-query -W -f='${Status}' syspulse 2>/dev/null | grep -q 'install ok installed'; then
  echo 'Verification container already has syspulse installed' >&2
  exit 1
fi
base="http://${VERIFY_NEXUS_HOST}:8081/repository/syspulse/"
install -d -m 755 /etc/apt/auth.conf.d
umask 077
printf 'machine %s\nlogin %s\npassword %s\n' \
  "$base" "$NEXUS_USER" "$NEXUS_PASSWORD" > /etc/apt/auth.conf.d/nexus.conf
umask 022
printf 'deb [arch=amd64 signed-by=/usr/share/keyrings/syspulse-archive-keyring.asc] %s %s %s\n' \
  "$base" "$APT_DIST" "$APT_COMPONENT" > /etc/apt/sources.list.d/syspulse.list
apt-get -o APT::Update::Error-Mode=any update
apt-cache policy syspulse
apt-cache policy syspulse | grep -F "${base%/}"
apt-get install -y --no-install-recommends "syspulse=${PKG_VERSION}"
test "$(dpkg-query -W -f='${Status}' syspulse)" = 'install ok installed'
test "$(dpkg-query -W -f='${Version}' syspulse)" = "$PKG_VERSION"
test "$(dpkg-query -W -f='${Architecture}' syspulse)" = amd64
dpkg-query -s syspulse
test "$(syspulse --version)" = "syspulse ${PKG_VERSION}"
test "$(sha256sum /usr/bin/syspulse | cut -d ' ' -f1)" = "$BINARY_SHA256"
syspulse --version
syspulse
echo 'VERIFIED: signed apt repository, exact package version and binary SHA256'
