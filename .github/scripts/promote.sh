#!/usr/bin/env bash
set -euo pipefail
repo=${GITHUB_REPOSITORY,,}
# Re-check remote tags after testing so an older build can't roll back latest.
latest=$(git ls-remote --tags --refs origin 'pnpm*' | cut -f2 | sed -nE 's@^refs/tags/pnpm([0-9]+\.[0-9]+\.[0-9]+)$@\1@p' | sort -V | tail -1)
[[ -n $latest ]]
for distro in arch alpine; do
  for variant in node node-dev node-aws node-aws-dev; do
    name="$distro-$variant"
    sources=("$repo:ci-$RUN-$name-amd64")
    if [[ $distro == alpine ]]; then sources+=("$repo:ci-$RUN-$name-arm64"); fi
    if [[ $PIN == true ]]; then
      tag="${name}_pnpm$PNPM_VERSION"
      status=$(curl -sSL --retry 3 -o /dev/null -w '%{http_code}' "https://hub.docker.com/v2/repositories/$repo/tags/$tag")
      case $status in
        404) docker buildx imagetools create -t "$repo:$tag" "${sources[@]}" ;;
        200) echo "Preserving existing $tag" ;;
        *) echo "Tag lookup failed: $status" >&2; exit 1 ;;
      esac
    fi
    if [[ $latest == "$PNPM_VERSION" ]]; then
      docker buildx imagetools create -t "$repo:$name" "${sources[@]}"
      docker buildx imagetools create -t "namesmt/images-$distro:$variant" "${sources[@]}"
    fi
  done
done
