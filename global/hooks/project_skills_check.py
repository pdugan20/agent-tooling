#!/usr/bin/env python3
"""SessionStart hook that says when a project's skills or plugins are missing or wrong.

It compares the project's list with what's on disk, using scripts/project_skills.py, and covers
repositories that were never set up. It makes no network calls, changes nothing, stays silent when
nothing is wrong, and never fails a chat. Codex and Claude Code both run it.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))


def main() -> int:
    try:
        import project_skills

        folder = Path(json.load(sys.stdin)["cwd"])
        # Claude Code sets this for its hooks. It doesn't read Codex's plugin settings.
        text = project_skills.report(folder, codex="CLAUDE_PROJECT_DIR" not in os.environ)
        if text:
            output = {"hookEventName": "SessionStart", "additionalContext": text}
            print(json.dumps({"hookSpecificOutput": output}))
    except Exception:
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
