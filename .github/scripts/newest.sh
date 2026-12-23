#!/usr/bin/env bash
# Read pnpm* tag names on stdin. Print the newest stable version for the floating tags.
# npm publishes a new major before its `latest` moves there. Hold the floating tags back until then.
set -euo pipefail
major=$(curl -fsSL --retry 3 https://registry.npmjs.org/-/package/pnpm/dist-tags |
  jq -er '.latest | split(".")[0] | tonumber')
sed -nE 's/^pnpm([0-9]+\.[0-9]+\.[0-9]+)$/\1/p' |
  awk -F. -v major="$major" '$1 >= 12 && $1 <= major' | sort -V | tail -1
