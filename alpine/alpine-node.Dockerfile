ARG ALPINE_VERSION=3.24

FROM node:lts-alpine${ALPINE_VERSION}
LABEL maintainer="dangquoctrung123@gmail.com"
ARG PNPM_VERSION=latest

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
RUN printf 'export PNPM_HOME="$PNPM_HOME"\ncase ":$PATH:" in\n  ":$PNPM_HOME/bin:"*) ;;\n  *) export PATH="$PNPM_HOME/bin:$PNPM_HOME:$PATH" ;;\nesac\n' \
  > /etc/profile.d/pnpm.sh
# Cache-buster: re-run the install when a new pnpm version is published.
# Uses the npm registry (not rate-limited) instead of the unauthenticated GitHub API.
ADD "https://registry.npmjs.org/-/package/pnpm/dist-tags" latest_pnpm
# PATH is exported inline: the installer writes to $PNPM_HOME/bin, and this shell
# started before that directory existed, so pnpm would not resolve otherwise.
RUN curl -fsSL https://get.pnpm.io/install.sh | PNPM_VERSION="$PNPM_VERSION" sh - \
  && export PATH="$PNPM_HOME/bin:$PATH" \
  && test -x "$PNPM_HOME/bin/pnpm" \
  && pnpm --version
# `export PATH` inline in every RUN that needs pnpm: with the zsh SHELL above,
# a bare `RUN pnpm ...` does not resolve it at build time.
RUN export PATH="$PNPM_HOME/bin:$PATH" \
  && pnpm i -g @antfu/ni && \
  touch ~/.nirc && \
  echo 'defaultAgent=pnpm' >> ~/.nirc && \
  echo 'globalAgent=pnpm' >> ~/.nirc
##

# Clear the ENTRYPOINT from node image
ENTRYPOINT []
