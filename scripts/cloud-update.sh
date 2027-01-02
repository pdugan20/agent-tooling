#!/usr/bin/env bash
# Start a new Cloud chat. This brings every checkout up to its latest default branch, lists the
# skills and prints the rules for the chat.
# Usage: bash cloud-update.sh [--note STAMP] [FOLDER]
#   FOLDER holds the checkouts and defaults to /workspace.
#   STAMP comes with the note that started the chat. An old one means a copy of the note is stale.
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

# gh stops working in an environment with repositories from two GitHub accounts, and every command
# that isn't about one repository's address then fails with a sign-in error. Say so at the start.
check_github() {
  local answer try
  [[ -n ${CODEX_ENVIRONMENT_ID:-} ]] && command -v gh >/dev/null || return 0
  for try in 1 2; do
    if answer=$(gh api user --jq .login 2>&1); then
      echo "GitHub: gh is signed in as $answer"
      return
    fi
    ((try == 2)) || sleep 2
  done
  if [[ $answer == *401* ]]; then
    echo "GitHub: gh can't sign in, so pull request commands will fail. See One GitHub account per" \
      "environment in global/reference/cloud-environments.md." >&2
  else
    echo "GitHub: couldn't check gh's sign-in: ${answer##*$'\n'}" >&2
  fi
  return 1
}

# The note lives in one file, and ChatGPT's settings need a copy of it. The stamp changes with the
# note. An old one fails this script, because a chat that only saw a warning still said it was ready.
check_note() {
  local file=$1/cloud-start-note.md current
  current=$(sed -n 's/.*--note \([0-9a-f]\{8\}\).*/\1/p' "$file")
  [[ -n $current && $2 == "$current" ]] && return
  echo "Problem: this chat was started with an old copy of the start note. The current one is in" \
    "global/reference/cloud-start-note.md. Tell Patrick to paste it into ChatGPT's Codex custom" \
    "instructions, or to update the launcher's Mac. Carry on with the rules above." >&2
  return 1
}

# In a function, so Bash has read all of it before this file updates itself.
main() {
  local folder=/workspace note="" git_dir failed=0 reference
  while (($#)); do
    case $1 in
      --note)
        note=${2:-}
        shift
        ;;
      *) folder=$1 ;;
    esac
    shift || true
  done
  reference=$(dirname "${BASH_SOURCE[0]}")/../global/reference
  for git_dir in "$folder"/*/.git; do
    [[ -e $git_dir ]] || continue
    update "$(dirname "$git_dir")" || failed=1
  done
  check_github || failed=1
  # Run the version that was just pulled. Code 3 means a skill is missing, which its output says.
  python3 "$(dirname "${BASH_SOURCE[0]}")/cloud_skills.py" "$folder" || (($? == 3)) || failed=1
  echo
  cat "$reference/cloud-chat-rules.md"
  check_note "$reference" "$note" || failed=1
  exit "$failed"
}
main "$@"
