#!/bin/bash
# Name this Codex Cloud chat. Usage: /bin/bash cloud-name-chat.sh NAME
#
# A Cloud chat has no tool for its own name, and Codex only sets one from a signed-in computer. So
# this asks the Mini, where a private script does it and leaves a name someone chose alone.
set -euo pipefail

# The connection's key is in the environment. Use the system's programs, because a project can put its
# own first on PATH.
export PATH=/usr/local/bin:/usr/bin:/bin

name=${1:-}
chat=${CODEX_THREAD_ID:-}
if (($# != 1)) || ! [[ $name =~ ^[a-z0-9]+(-[a-z0-9]+){0,3}$ ]]; then
  echo "Usage: /bin/bash cloud-name-chat.sh NAME, with one to four lowercase words joined by hyphens" >&2
  exit 2
fi
if ! [[ $chat =~ ^[0-9a-f-]{36}$ ]]; then
  echo "This isn't a Codex Cloud chat, so there's nothing to name." >&2
  exit 1
fi
# The Mini's shell expands the tilde, so it has to arrive as it is.
# shellcheck disable=SC2088
if ! python3 "$(dirname "${BASH_SOURCE[0]}")/mini_ssh.py" "~/.local/bin/cloud-chat-name $chat $name"; then
  echo "Couldn't name this chat. Carry on without it." >&2
  exit 1
fi
