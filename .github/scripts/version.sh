#!/usr/bin/env bash
set -euo pipefail
# Use the highest supported stable version, ignoring unrelated tags and previews.
latest=$(git tag --sort=-v:refname --list 'pnpm*' |
  awk '/^pnpm[0-9]+\.[0-9]+\.[0-9]+$/ && substr($0,5)+0 >= 12 {print substr($0,5); exit}')
version=${RELEASE:-$latest}
if [[ $GITHUB_REF_TYPE == tag ]]; then
  [[ $GITHUB_REF_NAME == pnpm* ]]
  version=${GITHUB_REF_NAME#pnpm}
fi
if [[ ! $version =~ ^([0-9]+)\.[0-9]+\.[0-9]+$ ]] || (( BASH_REMATCH[1] < 12 )); then
  echo "Expected a stable pnpm >=12 tag, got '$version'" >&2
  exit 1
fi
git rev-parse --verify "refs/tags/pnpm$version^{commit}" >/dev/null
echo "version=$version" >> "$GITHUB_OUTPUT"
