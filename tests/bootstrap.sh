#!/usr/bin/env bash
# Exercise the published stdin interface in a fresh container, twice.
set -euo pipefail
case $1 in
  arch) image=archlinux:latest ;;
  ubuntu) image=ubuntu:24.04 ;;
  alpine) image=alpine:3.24 ;;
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
  for run in 1 2; do
    cat /install | sudo -Hu developer bash
    grep -q "^untouched:.*:/bin/bash$" /etc/passwd
    grep -q "^developer:.*:/bin/zsh$" /etc/passwd
    test "$(grep -cx defaultAgent=pnpm .nirc)" = 1
  done
  sudo -Hu developer zsh -lic "
    set -e
    before=\$(command -v pnpm)
    major=\$(node -p \"process.versions.node.split(String.fromCharCode(46))[0]\")
    fnm install \$((major-2)) --use
    test \$(node -p \"parseInt(process.versions.node)\") -ne \$major
    test \$(command -v pnpm) = \$before
    pnpm --version
    command -v ni
  "
' sh "$1"
