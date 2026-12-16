#!/usr/bin/env bash
# Pass the active Oh My Zsh custom directory when calling from Zsh.
set -euo pipefail
install_fsh() {
  local custom=${1:-${ZSH_CUSTOM:-$HOME/.oh-my-zsh/custom}}
  local pin=a4bfd52db3701820a5617683835c0ba4b23ed0f5
  local dest="$custom/plugins/F-Sy-H" entry=F-Sy-H.plugin.zsh
  [[ $custom == /* ]] || { echo "Expected an absolute ZSH_CUSTOM path" >&2; return 1; }
  if [[ -s $dest/$entry && -r $dest/$entry ]]; then return 0; fi
  mkdir -p "$custom/plugins"
  work=$(mktemp -d "$custom/plugins/.fsh.XXXXXXXX")
  trap 'rm -rf "$work"' EXIT
  git init -q "$work/new"
  git -C "$work/new" fetch -q --depth=1 https://github.com/z-shell/F-Sy-H.git "$pin"
  git -C "$work/new" checkout -q --detach FETCH_HEAD
  test -s "$work/new/$entry"
  zsh -fn "$work/new/$entry"
  if [[ -e $dest || -L $dest ]]; then
    local backup="$dest.backup.${work##*.}"
    mv -T "$dest" "$backup"
    echo "Saved previous plugin at $backup"
  fi
  mv -T "$work/new" "$dest"
  test -r "$dest/$entry"
  echo "Installed $dest/$entry"
}
install_fsh "${1:-}" </dev/null
