#!/usr/bin/env bash
# Exercise the published stdin interface in a fresh container, twice.
set -euo pipefail
case $1 in
  arch) image=archlinux:latest ;;
  ubuntu) image=ubuntu:24.04 ;;
  alpine) image=alpine:latest ;;
  *) exit 2 ;;
esac
docker run --rm -v "$PWD/$1/$1-node-dev.sh:/install:ro" "$image" sh -ec '
  case "$1" in
    arch) pacman -Syu --noconfirm sudo ;;
    ubuntu) apt-get update; apt-get install -y sudo ca-certificates ;;
    alpine) apk add --no-cache bash shadow sudo ca-certificates ;;
  esac
  useradd -m -s /bin/bash developer
  useradd -m -s /bin/bash untouched
  echo "developer ALL=(ALL) NOPASSWD: ALL" > /etc/sudoers.d/bootstrap
  chmod 440 /etc/sudoers.d/bootstrap
  cd /home/developer
  other=$(grep "^untouched:" /etc/passwd)
  for run in 1 2; do
    cat /install | sudo -Hu developer bash
    for mode in -c -lc -lic; do
      output=$(sudo -Hu developer env -i HOME=/home/developer TERM=dumb PATH=/usr/local/bin:/usr/bin:/bin \
        zsh "$mode" "command -v fnm node npm pnpm ni >/dev/null && echo ready" 2>&1) || { echo "$output" >&2; exit 1; }
      test "$output" = ready || { echo "$output" >&2; exit 1; }
    done
    sudo -Hu developer env -i HOME=/home/developer PATH=/usr/local/bin:/usr/bin:/bin \
      bash -lc "command -v fnm && command -v node && command -v pnpm && command -v ni"
    test "$(grep -c "[.]linux-stuff[.]zsh" .zshrc)" = 1
    if [ "$1" = alpine ]; then
      sudo -Hu developer env -i HOME=/home/developer /bin/zsh -c "
        [[ \$FNM_ARCH == *-musl && \$FNM_NODE_DIST_MIRROR == https://unofficial-builds.nodejs.org/download/release ]]"
    fi
    grep -Fxq "$other" /etc/passwd || { echo "Unrelated account changed"; exit 1; }
    login=$(grep "^developer:" /etc/passwd | cut -d: -f7)
    test "$login" -ef "$(command -v zsh)" || { echo "Wrong login shell: $login"; exit 1; }
    test "$(grep -cx defaultAgent=pnpm .nirc)" = 1
  done
  sudo -Hu developer zsh -lic "test -z \"\$(bash -c : 2>&1)\"" || { echo "Shell locale is not installed"; exit 1; }
  sudo -Hu developer zsh -lic "
    set -e
    before=\$(command -v pnpm)
    major=\$(node -p \"parseInt(process.versions.node)\")
    fnm install \$((major-2)) --use
    test \$(node -p \"parseInt(process.versions.node)\") -ne \$major
    test \$(command -v pnpm) = \$before
    pnpm --version
    command -v ni
  "
' sh "$1"
