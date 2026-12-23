#!/usr/bin/env bash
# Delete this run's staging tags. Needs a Docker Hub token with delete permission.
set -euo pipefail
repo=${GITHUB_REPOSITORY,,}
token=$(jq -n '{identifier: "namesmt", secret: env.DOCKER_HUB_PAT}' |
  curl -fsS --retry 3 -H 'Content-Type: application/json' -d @- https://hub.docker.com/v2/auth/token |
  jq -er .access_token)
echo "::add-mask::$token"
kept=0
for name in {arch,alpine}-{node,node-dev,node-aws,node-aws-dev}-{amd64,arm64}; do
  [[ $name != arch-*-arm64 ]] || continue
  status=$(curl -sS --retry 3 -o /dev/null -w '%{http_code}' -X DELETE -H "Authorization: Bearer $token" \
    "https://hub.docker.com/v2/repositories/$repo/tags/ci-$RUN-$name/")
  # A run that failed while staging has no tag to delete.
  [[ $status == 20[0-9] || $status == 404 ]] || { echo "ci-$RUN-$name: HTTP $status"; kept=$((kept+1)); }
done
if (( kept )); then echo "::warning::$kept staging tags remain. DOCKER_HUB_PAT may lack delete permission."; fi
