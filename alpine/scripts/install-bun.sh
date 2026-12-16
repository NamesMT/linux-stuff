#!/bin/sh
set -eu
# Bun detects musl. Leave the system C library and gcompat alone.
apk add --no-cache bash curl unzip
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
curl -fsSL https://bun.sh/install -o "$tmp/bun.sh"
bash "$tmp/bun.sh"
"${BUN_INSTALL:-$HOME/.bun}/bin/bun" --version
