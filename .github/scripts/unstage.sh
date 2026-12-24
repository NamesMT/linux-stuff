#!/usr/bin/env bash
# Delete this run's staging tags, and any that earlier runs left behind. Needs a Docker Hub token with delete permission.
set -euo pipefail
repo=${GITHUB_REPOSITORY,,}
token=$(jq -n '{identifier: "namesmt", secret: env.DOCKER_HUB_PAT}' |
  curl -fsS --retry 3 -H 'Content-Type: application/json' -d @- https://hub.docker.com/v2/auth/token |
  jq -er .access_token)
echo "::add-mask::$token"
tags_url="https://hub.docker.com/v2/repositories/$repo/tags"
# Older than a day, so a run in progress keeps its own.
mapfile -t tags < <(curl -fsS --retry 3 "$tags_url/?page_size=100&name=ci-" |
  jq -r '.results[] | select((.name | test("^ci-[0-9]+-[0-9]+-(arch|alpine)-")) and (.last_updated[:19] + "Z" | fromdate) < now - 86400) | .name')
for name in {arch,alpine}-{node,node-dev,node-aws,node-aws-dev}-{amd64,arm64}; do
  [[ $name == arch-*-arm64 ]] || tags+=("ci-$RUN-$name")
done
kept=0
for tag in "${tags[@]}"; do
  status=$(curl -sS --retry 3 -o /dev/null -w '%{http_code}' -X DELETE -H "Authorization: Bearer $token" \
    "$tags_url/$tag/")
  # A run that failed while staging has no tag to delete.
  [[ $status == 20[0-9] || $status == 404 ]] || { echo "$tag: HTTP $status"; kept=$((kept+1)); }
done
if (( kept )); then echo "::warning::$kept staging tags remain. DOCKER_HUB_PAT may lack delete permission."; fi
