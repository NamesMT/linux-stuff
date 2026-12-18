#!/bin/sh

## What this?
## Writes /etc/profile.d/gitRemoteChanger.sh, which defines `git-ssh` and `git-https`.
## They flip the origin remote between https and ssh. One copy of the expressions,
## used by every dev image and host bootstrap.

set -eu

cat > /etc/profile.d/gitRemoteChanger.sh <<"EOF"
# Read the stored URL so Git's insteadOf rules never become part of the remote.
_linux_stuff_convert_origin() {
  local original converted
  original=$(git config --local --get-all remote.origin.url) || return 1
  # A single set-url cannot safely convert a multi-URL remote.
  case "$original" in
    *'
'*) return 1 ;;
  esac
  converted=$(printf '%s\n' "$original" | sed -E "$1") || return 1
  if [ "$converted" != "$original" ]; then
    git remote set-url origin "$converted"
  fi
}

git-ssh() {
  _linux_stuff_convert_origin 's,^https://([[:alnum:]_.-]+)/([^/].*)$,git@\1:\2,'
}

git-https() {
  _linux_stuff_convert_origin 's,^git@([[:alnum:]_.-]+):/?([^/].*)$,https://\1/\2,'
}
EOF

echo "Wrote /etc/profile.d/gitRemoteChanger.sh (git-ssh, git-https)"