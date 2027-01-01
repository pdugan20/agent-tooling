#!/usr/bin/env bash
# Make new Bash shells on a Codex Cloud computer use a project's pinned tools, such as its Node.
# Usage: bash cloud-tools-path.sh FOLDER...   The first folder wins. Running it again replaces the list.
#
# The Cloud image has its own Node. Installing another one isn't enough, because each command a chat
# runs starts a new shell. Run this from an environment's install script, after the tools are there.
set -euo pipefail

if ((!$#)); then
  echo "Usage: $0 FOLDER..." >&2
  exit 2
fi

folders=
for folder in "$@"; do
  if [[ $folder != /* || $folder == *:* || ! -d $folder ]]; then
    echo "Not a folder with a full path: $folder" >&2
    exit 1
  fi
  folders+="$folder:"
done

# This file only holds a path. A startup file must never run a script from a checkout, because a
# branch could change it.
env_file="$HOME/.cloud-tools-path"
# shellcheck disable=SC2016 # The new shell fills in its own PATH.
printf 'export PATH=%q"$PATH"\n' "$folders" >"$env_file.new"
mv "$env_file.new" "$env_file"

# A login shell reads only the first of these that exists.
profile="$HOME/.profile"
for candidate in "$HOME/.bash_profile" "$HOME/.bash_login"; do
  if [[ -f $candidate ]]; then
    profile=$candidate
    break
  fi
done
printf -v load '[ ! -r %q ] || . %q' "$env_file" "$env_file"
for file in "$profile" "$HOME/.bashrc"; do
  if ! grep -Fqx -- "$load" "$file" 2>/dev/null; then
    printf '\n# Pinned project tools, from agent-tooling/scripts/cloud-tools-path.sh\n%s\n' "$load" >>"$file"
  fi
done

# Something later in a startup file could still put another folder first. Check both kinds of shell.
check_shell() {
  local found
  # shellcheck disable=SC2016
  found=$(env -i HOME="$HOME" PATH=/usr/bin:/bin bash "$1" 'printf "\n%s" "$PATH"' 2>/dev/null | tail -n 1)
  if [[ $found != "$folders"* ]]; then
    echo "New shells don't put these tools first. Check $2." >&2
    exit 1
  fi
}
check_shell -ic "$HOME/.bashrc"
check_shell -lc "$profile"
echo "New Bash shells look here first: ${folders%:}"
