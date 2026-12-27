# syntax=docker/dockerfile:1
ARG ARCH_VERSION=latest

FROM node:lts-slim AS lts
FROM archlinux:${ARCH_VERSION} AS node
LABEL maintainer="dangquoctrung123@gmail.com"

## Install basic packages
# Use the same LTS channel as Alpine without installing a second Node via pacman.
COPY --from=lts /usr/local/bin/node /usr/local/bin/node
COPY --from=lts /usr/local/lib/node_modules/npm /usr/local/lib/node_modules/npm
COPY --from=lts /usr/local/include/node /usr/local/include/node
RUN ln -s ../lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm && \
    ln -s ../lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx
RUN --mount=type=cache,target=/var/cache/pacman/pkg,sharing=locked pacman -Syu --needed --noconfirm gcc-libs \
  zip unzip jq sudo less zsh curl wget

# Set zsh as the default shell
RUN sed -i 's|/root:/bin/bash$|/root:/bin/zsh|' /etc/passwd
SHELL ["/bin/zsh", "-lc"]
ENV SHELL=/bin/zsh
CMD ["/bin/zsh", "--login"]
##

## Install PNPM
# Standalone binary, not corepack: a corepack shim lives in the active Node's bin,
# so a Node upgrade strands it. This binary needs no Node at all.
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

FROM node AS node-dev
## +dev: enhancements for development :D
RUN --mount=type=cache,target=/var/cache/pacman/pkg,sharing=locked pacman -Syu --needed --noconfirm git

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
RUN --mount=type=cache,target=/var/cache/pacman/pkg,sharing=locked pacman -Syu --needed --noconfirm aws-cli-v2 mandoc

FROM node-dev AS node-aws-dev
RUN --mount=type=cache,target=/var/cache/pacman/pkg,sharing=locked pacman -Syu --needed --noconfirm aws-cli-v2 mandoc
