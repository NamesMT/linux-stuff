ARG ARCH_VERSION=latest

FROM archlinux:${ARCH_VERSION}
LABEL maintainer="dangquoctrung123@gmail.com"
ARG PNPM_VERSION=latest

## Install basic packages
# Arch has no official `node:` base image, so install Node's toolchain from pacman.
# Unlike Alpine (glibc is native to Arch), no gcompat/libstdc++ shims are needed.
# No `corepack` package: pnpm comes from its standalone binary below.
RUN pacman -Syu --noconfirm \
  nodejs npm \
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
# `export PATH` in every RUN that needs pnpm: the zsh SHELL layer below resets PATH
# from /etc/passwd at build time, so a bare `RUN pnpm ...` would not resolve it.
RUN export PATH="$PNPM_HOME/bin:$PATH" \
  && pnpm i -g @antfu/ni && \
  touch ~/.nirc && \
  echo 'defaultAgent=pnpm' >> ~/.nirc && \
  echo 'globalAgent=pnpm' >> ~/.nirc
##