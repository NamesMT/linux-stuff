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
  # su -, sshd and env -i start login shells without the image environment.
  docker run --rm "$image" env -i HOME=/root TERM=dumb EXPECTED="$PNPM_VERSION" /bin/zsh -lec '
    test "$(pnpm --version)" = "$EXPECTED"
    node --version
    command -v ni
    case ":$PATH:" in *::*) echo "Empty PATH entry: $PATH" >&2; exit 1 ;; esac
  '
  if [[ $variant == *aws* ]]; then
    docker run --rm "$image" sh -ec 'aws --version; AWS_PAGER="" aws help >/dev/null'
  fi
  if [[ $variant == *dev ]]; then
    output=$(docker run --rm --network=none -e TERM=dumb "$image" zsh -lic 'echo ready $TERM' 2>&1) || { echo "$output" >&2; exit 1; }
    test "$output" = "ready dumb" || { echo "$output" >&2; exit 1; }
    bash tests/run.sh "$image"
    # An uninstalled locale makes glibc bash warn and zsh count bytes.
    docker run --rm "$image" zsh -lic 'x=é; (( ${#x} == 1 )) && test -z "$(bash -c : 2>&1)"'
    docker run --rm "$image" sh -ec 'cd ~/.oh-my-zsh/custom
      test -s themes/spaceship-prompt/spaceship.zsh
      test ! -e themes/spaceship-prompt/.git
      test ! -e plugins/zsh-autosuggestions/.git
      test ! -e plugins/zsh-completions/.git'
  fi
  docker image inspect --format '{{.Size}}' "$image"
done
