#!/bin/bash

set -euo pipefail

if [[ ! ${NEW_USER:-} =~ ^[a-z_][a-z0-9_-]*$ ]]; then
  echo "Error: \$NEW_USER is missing or invalid" >&2
  exit 1
fi

## What's this?
## Script to initialize a new Arch Linux installation: init & update databases, packages, create new user.
## NOTE: this script enables sudo for the `wheel` group.

# Update package database, keychain, and trust database
pacman-key --init
pacman-key --populate archlinux
pacman -Syu archlinux-keyring sudo --noconfirm

if ! id -u "$NEW_USER" >/dev/null 2>&1; then
  useradd -m -G wheel -s /bin/bash "$NEW_USER"
else
  usermod -aG wheel "$NEW_USER"
fi
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
echo '%wheel ALL=(ALL:ALL) ALL' > "$tmp/wheel"
visudo -cf "$tmp/wheel"
install -Dm440 "$tmp/wheel" /etc/sudoers.d/90-linux-stuff-wheel
visudo -c
if [[ $(passwd -S "$NEW_USER" | awk '{print $2}') != P ]]; then
  echo "Set a password for sudo with: passwd $NEW_USER"
  if [[ -t 2 ]]; then passwd "$NEW_USER" </dev/tty; fi
fi

update_wsl() {
  awk -v name="$NEW_USER" '
    { sub(/\r$/, "") }
    /^[[:space:]]*\[/ {
      user = ($0 ~ /^[[:space:]]*\[user\][[:space:]]*([#;].*)?$/)
      if (user && !seen++) { print; print "default=" name; next }
    }
    user && /^[[:space:]]*default[[:space:]]*=/ { next }
    { print }
    END { if (!seen) print "[user]\ndefault=" name }
  ' "$1"
}
if [[ -f /etc/wsl.conf ]] || grep -qi microsoft /proc/sys/kernel/osrelease; then
  touch /etc/wsl.conf
  update_wsl /etc/wsl.conf > "$tmp/wsl.conf"
  cat "$tmp/wsl.conf" > /etc/wsl.conf
fi
echo "Log in with su - $NEW_USER"
