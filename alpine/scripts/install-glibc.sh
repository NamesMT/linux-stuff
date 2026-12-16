#!/bin/sh
set -eu
# Optional, x86_64 only. Trust only a key already installed by the administrator.
[ "$(uname -m)" = x86_64 ] || { echo 'Requires x86_64' >&2; exit 1; }
version=2.35-r1
base="https://github.com/sgerrand/alpine-pkg-glibc/releases/download/$version"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cd "$tmp"
for pkg in glibc glibc-bin; do
  file="$pkg-$version.apk"
  curl -fsSLO "$base/$file"
  apk verify "$file"
done
apk add --no-cache ./glibc-*.apk
