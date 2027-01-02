#!/usr/bin/env python3
"""Print the Codex plugins from configured marketplaces, like codex plugin list --json does.

Plugins tied to the ChatGPT account are left out. Setup doesn't install them, and Codex waits for
OpenAI's server to list them. On January 1, 2027 that took over 130 seconds without an answer.
features.remote_plugin is the documented name of that catalog:
https://learn.chatgpt.com/docs/config-file/config-reference
"""

import os
import subprocess
import sys

COMMAND = ["codex", "plugin", "list", "--json", "--disable", "remote_plugin"]


def main() -> int:
    seconds = float(os.environ.get("CODEX_PLUGINS_SECONDS", "30"))
    try:
        # Ask from outside any project, because a project's list can turn these off.
        result = subprocess.run(
            COMMAND, cwd="/", stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, timeout=seconds
        )
    except subprocess.TimeoutExpired:
        print(f"No answer after {seconds:g} seconds from: {' '.join(COMMAND)}", file=sys.stderr)
        return 1
    sys.stdout.buffer.write(result.stdout)
    return result.returncode


if __name__ == "__main__":
    sys.exit(main())
