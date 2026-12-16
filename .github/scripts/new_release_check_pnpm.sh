#!/usr/bin/env bash
set -euo pipefail
# Read the complete npm version list. Restrict repairs to the new layout era.
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
curl -fsSL --retry 3 https://registry.npmjs.org/pnpm -o "$tmp/registry"
jq -er '.versions | keys[] | select(test("^[0-9]+\\.[0-9]+\\.[0-9]+$"))' "$tmp/registry" |
  sort -V | awk -F. '$1>12 || ($1==12 && $2>=29)' > "$tmp/releases"
test -s "$tmp/releases"
repo=${GITHUB_REPOSITORY,,}
url="https://hub.docker.com/v2/repositories/$repo/tags?page_size=100"
while [[ -n $url ]]; do
  curl -fsSL --retry 3 "$url" -o "$tmp/page"
  jq -r '.results[].name' "$tmp/page" >> "$tmp/tags"
  url=$(jq -r '.next // empty' "$tmp/page")
done
# Newest first. A partial dispatch or failed build remains eligible tomorrow.
count=0
while read -r version; do
  tag="pnpm$version"
  if ! git show-ref --verify --quiet "refs/tags/$tag"; then
    git tag "$tag"
    git push origin "refs/tags/$tag"
  fi
  missing=false
  for distro in arch alpine; do
    for variant in node node-dev node-aws node-aws-dev; do
      grep -Fxq "$distro-${variant}_$tag" "$tmp/tags" || missing=true
    done
  done
  if [[ $missing == true ]]; then
    gh workflow run images.yml --ref main -f release="$version"
    count=$((count+1))
    if (( count >= 3 )); then break; fi
  fi
done < <(tac "$tmp/releases")
