#!/bin/sh

## What this?
## Writes /etc/profile.d/gitRemoteChanger.sh, which defines `git-ssh` and `git-https`.
## They flip the origin remote between https and ssh. One copy of the expressions,
## used by every dev image and host bootstrap.

set -eu

cat > /etc/profile.d/gitRemoteChanger.sh <<"EOF"
# Switch the origin remote to ssh: https://host/owner/repo -> git@host:owner/repo
git-ssh() {
  git remote set-url origin "$(git remote get-url origin | sed -E 's,^https://([^/]*)/(.*)$,git@\1:\2,')"
}

# Switch the origin remote to https: git@host:owner/repo -> https://host/owner/repo
git-https() {
  git remote set-url origin "$(git remote get-url origin | sed -E 's,^git@([^:]*):/?(.*)$,https://\1/\2,')"
}
EOF

echo "Wrote /etc/profile.d/gitRemoteChanger.sh (git-ssh, git-https)"