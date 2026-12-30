#!/bin/bash

set -euo pipefail

# Packages needed to run Android Studio, the SDK command-line tools and the emulator, windowed or headless.
# JDK 21 is an LTS release; Gradle often lags behind the newest JDK.
# avdmanager calls `which`, and wrongly reports that Java is missing without it.
sudo pacman -S --needed --noconfirm \
  jdk21-openjdk unzip which \
  fontconfig freetype2 noto-fonts noto-fonts-cjk noto-fonts-emoji ttf-dejavu \
  libbsd libglvnd libice libpulse libsm mesa vulkan-icd-loader vulkan-mesa-layers \
  libx11 libxcb libxcomposite libxcursor libxdamage libxext libxfixes libxi libxkbcommon libxkbcommon-x11 \
  libxkbfile libxrandr libxrender libxtst \
  xcb-util xcb-util-cursor xcb-util-image xcb-util-keysyms xcb-util-renderutil xcb-util-wm
