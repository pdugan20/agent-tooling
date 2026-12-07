#!/usr/bin/env python3
"""Hold motion edits to the review that global AGENTS.md requires.

The "Motion and animation work" rule says to load the motion skills before
building or changing motion and to run review-animations before reporting it.
Agents read the skills early and then work from memory, or skip the review, so
this hook acts at the two moments that matter.

PostToolUse: when an edit touches motion code (transitions, keyframes, easing,
springs, transforms), it marks the session as having unreviewed motion and
puts the standards and the review requirement in the agent's context. The
first motion edit in a session gets the full text, later ones a short line.

Stop: when the session has unreviewed motion and the finished reply never
mentions review-animations, it sends the reply back once. The agent either
runs the review and includes its findings, or says plainly that the motion is
unreviewed. A reply that mentions review-animations clears the mark, and the
next motion edit sets it again.

Claude and Codex send the same fields used here. Shell commands count only
when they write a file, so searching for "transition" does not trigger it.
Exit 0 lets everything through; the hook never fails a turn because it could
not read its input or its state.
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path

STATE_DIR = Path(
    os.environ.get(
        "MOTION_REVIEW_STATE_DIR", str(Path(tempfile.gettempdir()) / "agent-motion-review")
    )
)

EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "apply_patch", "functions.apply_patch"}
SHELL_TOOLS = {"Bash", "exec_command", "shell", "shell_command", "functions.exec_command"}

MOTION_RE = re.compile(
    r"transition|@keyframes|\banimation\b|animation-|cubic-bezier|\bease(?:-in|-out|-in-out)?\b"
    r"|--motion-|\bspring\b|\bbounce\b|\bstiffness\b|scale\(|\bscale\s*:|translate[XYZ3]?\("
    r"|framer-motion|motion/react|useAnimate|AnimatePresence|ViewTransition|startViewTransition"
    r"|\.animate\(|withAnimation|\.animation\(|(?<![\w-])(?:duration|delay|animate)-[\w\[]",
)
# Shell commands that write files: redirects, tee, in-place edits, patches.
SHELL_WRITE_RE = re.compile(
    r"(?<![<>&\d])>{1,2}\s*[\w./~\"'$]|\btee\b|\bsed\s+-i|\bperl\s+-[a-z]*i|apply_patch"
)
PATCH_FILE_RE = re.compile(r"^\*\*\* (?:Add|Update) File: (.+)$", re.MULTILINE)
# Files that describe motion without running it.
PROSE_SUFFIXES = (".md", ".mdx", ".txt", ".json", ".yml", ".yaml", ".toml")

FULL_CONTEXT = (
    "This edit changes motion. Global AGENTS.md, Motion and animation work, applies now. Load"
    " the animate skill (choreograph too when several elements move together, "
    "animation-performance when it plays during navigation, loading or hydration) and apply "
    "it to this change. Motion you copy or keep from existing code counts as motion you "
    "build: review it the same way, and when it fails, tell Patrick instead of carrying it "
    "forward. Before you report the work or ask Patrick to look at it, run review-animations "
    "on the result, fix everything it blocks, and include its findings table in your reply. "
    "In Claude, where review-animations is user-invocable only, stop at that point and ask "
    "Patrick to run /review-animations on the change instead of reviewing it yourself. "
    "Standards to hold meanwhile: entrances and exits use a strong ease-out such as "
    "cubic-bezier(0.23, 1, 0.32, 1); never ease-in; no curve with a y value outside 0-1 and "
    "no spring bounce; menus and popovers open in 150-250ms from 0.95-0.97 scale at their "
    "trigger; UI motion stays at or under 300ms; animate transform and opacity."
)
SHORT_CONTEXT = (
    "Another motion edit. Run review-animations on the result and include its findings table "
    "before reporting or asking Patrick to look. In Claude, ask Patrick to run "
    "/review-animations."
)
STOP_REASON = (
    "You changed motion code in this session and this reply does not show a review-animations"
    " pass. If the reply reports the motion work or asks Patrick to look at it, run "
    "review-animations on the result now, fix what it blocks, and include its findings table."
    " In Claude, where review-animations is user-invocable only, ask Patrick to run "
    "/review-animations on the change instead. Otherwise add one plain sentence saying the "
    "motion has not been through review-animations yet. Keep everything else the same."
)


def edited_files(tool_input: dict) -> list[str]:
    paths = [str(tool_input[key]) for key in ("file_path", "path") if tool_input.get(key)]
    for value in tool_input.values():
        if isinstance(value, str):
            paths += [match.strip() for match in PATCH_FILE_RE.findall(value)]
    return paths


def touches_motion(tool_name: str, tool_input: object) -> bool:
    if tool_name not in EDIT_TOOLS and tool_name not in SHELL_TOOLS:
        return False
    if isinstance(tool_input, str):
        tool_input = {"input": tool_input}
    if not isinstance(tool_input, dict):
        return False
    text = json.dumps(tool_input)
    if tool_name in SHELL_TOOLS and not SHELL_WRITE_RE.search(text):
        return False
    files = edited_files(tool_input)
    if files and all(path.lower().endswith(PROSE_SUFFIXES) for path in files):
        return False
    return bool(MOTION_RE.search(text))


def state_file(session_id: object) -> Path:
    name = re.sub(r"[^\w.-]", "_", str(session_id or "unknown"))
    return STATE_DIR / name


def on_post_tool_use(payload: dict) -> int:
    if not touches_motion(str(payload.get("tool_name", "")), payload.get("tool_input")):
        return 0
    marker = state_file(payload.get("session_id"))
    seen_before = marker.exists()
    try:
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        marker.write_text("pending\n", encoding="utf-8")
    except OSError:
        pass
    output = {
        "hookSpecificOutput": {
            "hookEventName": "PostToolUse",
            "additionalContext": SHORT_CONTEXT if seen_before else FULL_CONTEXT,
        }
    }
    print(json.dumps(output))
    return 0


def on_stop(payload: dict) -> int:
    marker = state_file(payload.get("session_id"))
    try:
        pending = marker.read_text(encoding="utf-8").strip() == "pending"
    except OSError:
        return 0
    if not pending:
        return 0
    message = payload.get("last_assistant_message") or ""
    if "review-animations" in message:
        with contextlib.suppress(OSError):
            marker.write_text("reviewed\n", encoding="utf-8")
        return 0
    if payload.get("stop_hook_active"):
        return 0
    print(STOP_REASON, file=sys.stderr)
    return 2


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        return 0
    if not isinstance(payload, dict):
        return 0
    event = payload.get("hook_event_name")
    if event == "PostToolUse":
        return on_post_tool_use(payload)
    if event == "Stop":
        return on_stop(payload)
    return 0


if __name__ == "__main__":
    sys.exit(main())
