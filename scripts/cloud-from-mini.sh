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
# Git splits this address at spaces, and reads % as an escape.
connection=$here/mini_ssh.py
connection=${connection//%/%%}
connection=${connection// /% }
# The Mini's shell expands the tilde.
url="ext::python3 $connection ~/.local/bin/cloud-serve-repo $name"

if [[ ! -e $checkout/.git ]]; then
  git -c protocol.ext.allow=always clone --quiet "$url" "$checkout"
elif ! git -c protocol.ext.allow=always ls-remote "$url" HEAD >/dev/null; then
  echo "$name: couldn't read it from the Mini, so nothing changed" >&2
  exit 1
fi
# Git refuses this kind of address by default. Allow it for this checkout alone.
git -C "$checkout" config protocol.ext.allow always
git -C "$checkout" remote set-url origin "$url"
# A dry run against the address above looks like it works. This makes every push fail at once.
git -C "$checkout" config --replace-all remote.origin.pushurl "read-only, change it from a Mac"
git -C "$checkout" fetch --quiet origin
echo "$name: reads from the Mini"
