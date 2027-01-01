#!/usr/bin/env bash
# Make a checkout in a Cloud computer read from the Mini instead of GitHub.
# Usage: bash cloud-from-mini.sh NAME [FOLDER]   FOLDER holds the checkouts and defaults to /workspace.
#
# An environment should only attach repositories from one GitHub account, or gh stops working there.
# This is for a private one from another account. It clones the checkout when it's missing, and only
# reads. A program on the Mini decides which repositories it shares.
set -euo pipefail

name=${1:-}
folder=${2:-/workspace}
if ! [[ $name =~ ^[a-zA-Z0-9][a-zA-Z0-9._-]*$ ]]; then
  echo "Usage: bash cloud-from-mini.sh NAME [FOLDER]" >&2
  exit 2
fi
here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
checkout=$folder/$name
# The Mini's shell expands the tilde.
url="ext::python3 $here/mini_ssh.py ~/.local/bin/cloud-serve-repo $name"

if [[ ! -e $checkout/.git ]]; then
  git -c protocol.ext.allow=always clone --quiet "$url" "$checkout"
fi
# Git refuses this kind of address by default. Allow it for this checkout alone.
git -C "$checkout" config protocol.ext.allow always
git -C "$checkout" remote set-url origin "$url"
git -C "$checkout" fetch --quiet origin
echo "$name: reads from the Mini"
