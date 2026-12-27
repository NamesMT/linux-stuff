# syntax=docker/dockerfile:1
# Empty follows the current Alpine. A pinned release stops getting Node updates once
# upstream drops it, and builds stay green. Override only for a one-off build.
ARG ALPINE_VERSION=

FROM node:lts-alpine${ALPINE_VERSION} AS node
LABEL maintainer="dangquoctrung123@gmail.com"

## Install basic packages
RUN apk add --no-cache \
  gcompat libstdc++ \
  zip unzip jq sudo less zsh curl wget

# Set zsh as the default shell
RUN sed -i 's|/root:/bin/ash$|/root:/bin/zsh|' /etc/passwd
SHELL ["/bin/zsh", "-lc"]
ENV SHELL=/bin/zsh
CMD ["/bin/zsh", "--login"]
##

## Install PNPM
# Standalone binary, not corepack: a corepack shim lives in the active Node's bin,
# so a Node upgrade (or fnm on the host) can strand it. The binary needs no Node.
# Target 12.x or newer: on musl, 11.x has no working arm64 build and 10.x installs
# to a different layout, so both fail the guard below. See AGENTS.md.
ENV PNPM_HOME="/root/.local/share/pnpm"
ENV PATH="$PNPM_HOME/bin:$PNPM_HOME:$PATH"
# ENV PATH alone is not enough: the zsh SHELL for RUN resets PATH from /etc/passwd at
# build time, and /etc/zsh/zprofile sources /etc/profile, which rebuilds it again. A
# profile.d file is the one place sourced (and surviving) in every shell mode.
RUN printf 'export PNPM_HOME="${PNPM_HOME:-%s}"\ncase ":$PATH:" in\n  ":$PNPM_HOME/bin:"*) ;;\n  *) export PATH="$PNPM_HOME/bin:$PNPM_HOME:$PATH" ;;\nesac\n' "$PNPM_HOME" \
  > /etc/profile.d/pnpm.sh
ARG PNPM_VERSION
RUN curl -fsSL https://get.pnpm.io/install.sh -o /tmp/install-pnpm.sh && \
    PNPM_VERSION="$PNPM_VERSION" sh /tmp/install-pnpm.sh && \
    rm /tmp/install-pnpm.sh && export PATH="$PNPM_HOME/bin:$PATH" && \
    test -x "$PNPM_HOME/bin/pnpm" && \
    test "$(pnpm --version)" = "$PNPM_VERSION" && \
    pnpm i -g @antfu/ni && \
    printf '%s\n' defaultAgent=pnpm globalAgent=pnpm > ~/.nirc
ENTRYPOINT []

FROM node AS node-dev
## +dev: enhancements for development :D
RUN apk add --no-cache git bash

# Adding a simple command to change git remote connection from/to ssh/https.
# The expressions live in scripts/git-remote-changer.sh, shared with the host bootstraps.
RUN --mount=type=bind,source=scripts/git-remote-changer.sh,target=/tmp/remote.sh sh /tmp/remote.sh

# The clones carry full histories. Drop them in this layer, or they stay in the image.
RUN --mount=type=bind,source=scripts/bootstrap/omz,target=/tmp/omz bash -euo pipefail -c '\
  tmp=$(mktemp -d); . /tmp/omz; install_omz; \
  rm -rf "$tmp" "$HOME"/.oh-my-zsh/custom/{plugins,themes}/*/.git'

RUN --mount=type=bind,source=scripts/install-fsh.sh,target=/tmp/fsh.sh bash /tmp/fsh.sh

RUN --mount=type=bind,source=scripts/bootstrap/autocomplete,target=/tmp/autocomplete bash -eu /tmp/autocomplete

RUN --mount=type=bind,source=scripts/bootstrap/zasync,target=/tmp/zasync bash -eu /tmp/zasync

RUN --mount=type=bind,source=scripts/interactive.zsh,target=/tmp/interactive.zsh cat /tmp/interactive.zsh >> "$HOME/.zshrc"

FROM node AS node-aws
# `mandoc` instead of the larger `groff`, so `aws help` can render its man pages.
RUN apk add --no-cache aws-cli mandoc

FROM node-dev AS node-aws-dev
RUN apk add --no-cache aws-cli mandoc
