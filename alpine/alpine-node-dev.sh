#!/bin/bash

set -e

## Note: not tested for non-root user installation, open issue/pr if needed

## What this?
## Script to install an opinionated dev environment, check out: gh:namesmt/linux-stuff

# Install basic packages
sudo apk update
sudo apk add --no-cache \
  gcompat libstdc++ \
  zip unzip jq sudo git less zsh curl wget

# Configures zsh (curl + guard: a failed fetch must abort, not silently install nothing)
curl -fsSL -o /tmp/zsh-in-docker.sh \
  https://github.com/deluan/zsh-in-docker/releases/latest/download/zsh-in-docker.sh
sh -c "$(cat /tmp/zsh-in-docker.sh)" -- \
  -x \
  -t https://github.com/spaceship-prompt/spaceship-prompt \
  -a 'SPACESHIP_USER_SHOW=false' \
  -a 'SPACESHIP_DIR_TRUNC_REPO=false' \
  -p command-not-found \
  -p git \
  -p z \
  -p https://github.com/zsh-users/zsh-autosuggestions \
  -p https://github.com/zsh-users/zsh-completions \
  -p https://github.com/z-shell/F-Sy-H \
  -p zsh-autocomplete
test -f "$HOME/.zshrc"

# Pinned — rationale in AGENTS.md (real-time completion breaks after b7393e8).
git clone -q https://github.com/marlonrichert/zsh-autocomplete.git \
  "$HOME/.oh-my-zsh/custom/plugins/zsh-autocomplete"
git -C "$HOME/.oh-my-zsh/custom/plugins/zsh-autocomplete" checkout -q b7393e8fcb7ec05d0aff198486d54465358b8164

# set zsh as default shell
sudo sed -i 's|/root:/bin/ash|/root:/bin/zsh|' /etc/passwd
sudo sed -i 's|/root:/bin/sh|/root:/bin/zsh|' /etc/passwd
export SHELL=/bin/zsh

# Install fnm (patched for alpine zsh) and install lts node using fnm.
# Sourced in the current shell rather than only by a new one, so the rest of this
# script can use fnm; never depend on ~/.zshrc being re-read here.
wget https://raw.githubusercontent.com/NamesMT/linux-stuff/main/alpine/scripts/install-fnm.sh -O- | sh
export PATH="$HOME/.local/share/fnm:$PATH"
eval "$(fnm env --shell=bash)"
fnm install --lts
eval "$(fnm env --shell=bash)"

# Install pnpm as a standalone binary, outside Node's bin directory.
# Corepack's pnpm shim is written into the *active* Node's bin, so switching fnm
# versions made pnpm disappear; this binary does not depend on Node at all.
# The installer edits .zshrc, which this Bash process won't read.
export PNPM_HOME="${PNPM_HOME:-${XDG_DATA_HOME:-$HOME/.local/share}/pnpm}"
(set -o pipefail; curl -fsSL https://get.pnpm.io/install.sh | bash -) || exit 1
export PATH="$PNPM_HOME/bin:$PATH"
test -x "$PNPM_HOME/bin/pnpm"

# Install ni
pnpm i -g @antfu/ni
printf '%s\n' 'defaultAgent=pnpm' 'globalAgent=pnpm' >> "$HOME/.nirc"

# Adding a simple command to change git remote connection from/to ssh/https
curl -fsSL \
  https://raw.githubusercontent.com/NamesMT/linux-stuff/main/scripts/git-remote-changer.sh \
  -o /tmp/git-remote-changer.sh
sudo sh /tmp/git-remote-changer.sh

echo "All done, please restart / open a new zsh shell to ensure everything is loaded correctly"
