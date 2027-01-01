#!/usr/bin/env bash
# Bring every checkout in a new Cloud chat up to its latest default branch, then list its skills.
# Usage: bash cloud-update.sh [FOLDER]   FOLDER holds the checkouts and defaults to /workspace.
#
# A published environment opens with the code from when it was last published or refreshed.
# This only moves a checkout forward. One with edits, or commits of its own, stays as it is.
set -euo pipefail

update() {
  local repo=$1 name branch before
  name=$(basename "$repo")
  if [[ -n $(git -C "$repo" status --porcelain) ]]; then
    echo "$name: left alone, it has edits"
    return
  fi
  branch=$(git -C "$repo" ls-remote --symref origin HEAD | sed -n 's#^ref: refs/heads/\(.*\)[[:space:]]HEAD$#\1#p')
  if [[ -z $branch ]] || ! git -C "$repo" fetch --quiet origin "$branch"; then
    echo "$name: couldn't reach its remote" >&2
    return 1
  fi
  before=$(git -C "$repo" rev-parse HEAD)
  if ! git -C "$repo" merge-base --is-ancestor HEAD FETCH_HEAD; then
    echo "$name: left alone, it has commits that aren't on $branch"
    return
  fi
  if ! git -C "$repo" merge --quiet --ff-only FETCH_HEAD; then
    echo "$name: couldn't move it forward" >&2
    return 1
  fi
  echo "$name: new commits: $(git -C "$repo" rev-list --count "$before..HEAD"), now at $(git -C "$repo" rev-parse --short HEAD)"
}

# In a function, so Bash has read all of it before this file updates itself.
main() {
  local folder=${1:-/workspace} git_dir failed=0
  for git_dir in "$folder"/*/.git; do
    [[ -e $git_dir ]] || continue
    update "$(dirname "$git_dir")" || failed=1
  done
  # Run the version that was just pulled. Code 3 means a skill is missing, which its output says.
  python3 "$(dirname "${BASH_SOURCE[0]}")/cloud_skills.py" "$folder" || (($? == 3)) || failed=1
  exit "$failed"
}
main "$@"
