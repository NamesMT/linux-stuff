#!/usr/bin/env bash
set -euo pipefail
if [[ $GITHUB_REF_TYPE == tag ]]; then
  [[ $GITHUB_REF_NAME == pnpm* ]]
  version=${GITHUB_REF_NAME#pnpm}
elif [[ -n ${RELEASE:-} ]]; then
  version=$RELEASE
else
  version=$(git tag --list 'pnpm*' | bash "$(dirname "$0")/newest.sh")
fi
if [[ ! $version =~ ^([0-9]+)\.[0-9]+\.[0-9]+$ ]] || (( BASH_REMATCH[1] < 12 )); then
  echo "Expected a stable pnpm >=12 tag, got '$version'" >&2
  exit 1
fi
git rev-parse --verify "refs/tags/pnpm$version^{commit}" >/dev/null
echo "version=$version" >> "$GITHUB_OUTPUT"
