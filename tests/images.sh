#!/usr/bin/env bash
set -euo pipefail
for variant in node node-dev node-aws node-aws-dev; do
  image="local/$DISTRO-$variant:candidate"
  docker run --rm -e EXPECTED="$PNPM_VERSION" "$image" zsh -lec '
    node -e "if (!process.release.lts) process.exit(1)"
    npm --version
    test "$(pnpm --version)" = "$EXPECTED"
    command -v ni
  '
  if [[ $variant == *aws* ]]; then
    docker run --rm "$image" sh -ec 'aws --version; AWS_PAGER="" aws help >/dev/null'
  fi
  if [[ $variant == *dev ]]; then bash tests/run.sh "$image"; fi
  docker image inspect --format '{{.Size}}' "$image"
done
