#!/usr/bin/env bash
set -euo pipefail
: "${PKG_VERSION:?PKG_VERSION is required}"
: "${SOURCE_DATE_EPOCH:?SOURCE_DATE_EPOCH is required}"
pkg_root="build/syspulse_${PKG_VERSION}"
mkdir -p "$pkg_root/DEBIAN" "$pkg_root/usr/bin" dist
install -m 755 dist/syspulse "$pkg_root/usr/bin/syspulse"
sed "s/@VERSION@/${PKG_VERSION}/g" packaging/control.in > "$pkg_root/DEBIAN/control"
(cd "$pkg_root" && md5sum usr/bin/syspulse > DEBIAN/md5sums)
chmod 755 "$pkg_root" "$pkg_root/DEBIAN" "$pkg_root/usr" "$pkg_root/usr/bin"
chmod 644 "$pkg_root/DEBIAN/control" "$pkg_root/DEBIAN/md5sums"
find "$pkg_root" -exec touch -d "@${SOURCE_DATE_EPOCH}" {} +
deb="dist/syspulse_${PKG_VERSION}_amd64.deb"
dpkg-deb --build --root-owner-group --uniform-compression -Zgzip "$pkg_root" "$deb"
dpkg-deb --info "$deb" | tee dist/package-info.txt
dpkg-deb --contents "$deb"
sha256sum "$deb" > "${deb}.sha256"
