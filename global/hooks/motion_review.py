#!/usr/bin/env python3
"""Hold motion edits to the review that the motion-workflow skill requires.

Global AGENTS.md points motion work to the motion-workflow skill, which says to
load the motion skills before building or changing motion and to run
review-animations before reporting it.
Agents read the skills early and then work from memory, or skip the review, so
this hook acts at the two moments that matter.

PostToolUse: when an edit touches motion code (transitions, keyframes, easing,
springs, transforms), it marks the session as having unreviewed motion and
puts the standards and the review requirement in the agent's context. The
first motion edit in a session gets the full text, later ones a short line.

Stop: remind once after a motion edit if the reply omits review-animations.
Leave unrelated replies alone. A new motion edit arms the reminder again.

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
import shlex
import sys
import tempfile
from collections.abc import Iterator
from pathlib import Path

STATE_DIR = Path(
    os.environ.get(
        "MOTION_REVIEW_STATE_DIR", str(Path(tempfile.gettempdir()) / "agent-motion-review")
    )
)

EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "apply_patch", "functions.apply_patch"}
SHELL_TOOLS = {"Bash", "exec_command", "shell", "shell_command", "functions.exec_command"}

MOTION_RE = re.compile(
    r"\btransition(?:\b|[A-Z])|@keyframes|\banimation\b|animation-|cubic-bezier|\bease\b"
    r"|--motion-|\bspring\b|\bbounce\b|\bstiffness\b|scale\(|\bscale\s*:|translate[XYZ3]?\("
    r"|framer-motion|motion/react|useAnimate|AnimatePresence|ViewTransition|startViewTransition"
    r"|\.animate\(|withAnimation|\.animation\(|(?<![\w-])(?:duration|delay|animate)-[\w\[]",
)
PATCH_FILE_RE = re.compile(r"^\*\*\* (?:Add|Update|Delete) File: (.+)$", re.MULTILINE)
# A static image export sets its resolution with `scale`, as in
# `.render({ format: "png", scale: 2 })`. Only that numeric option is set aside, so other
# motion on the same line still counts. Options split across lines or holding a comment
# are left as they are.
RENDER_OPTIONS_RE = re.compile(r"\.render\(\s*\{[^{}]*\}\s*\)")
COMMENT_RE = re.compile(r"/[*/]|\*/")
PNG_FORMAT_RE = re.compile(r"""[{,]\s*(["']?)format\1\s*:\s*(["'])png\2\s*[,}]""")
NUMERIC_SCALE_RE = re.compile(
    r"([{,]\s*)scale\s*:\s*(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?(?=\s*[,}])"
)
# Files that describe motion without running it.
PROSE_SUFFIXES = (".md", ".mdx", ".txt", ".json", ".yml", ".yaml", ".toml", ".log")
# The detector and its regression fixtures contain literal UI examples.
DETECTOR_FILES = ("global/hooks/motion_review.py", "scripts/test_motion_review.py")

FULL_CONTEXT = (
    "This edit changes motion. The motion-workflow skill applies now. Load"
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
    "If this reply reports motion work or asks Patrick to look at it, run "
    "review-animations on the result now, fix what it blocks, and include its findings table."
    " In Claude, where review-animations is user-invocable only, ask Patrick to run "
    "/review-animations on the change instead. If this reply is unrelated or the edit was "
    "misclassified, leave the reply unchanged. Do not add a motion disclaimer."
)


def code_target(path: str) -> bool:
    return (
        bool(path)
        and path != "/dev/null"
        and not path.lower().endswith(PROSE_SUFFIXES + DETECTOR_FILES)
    )


def without_png_export_scale(line: str) -> str:
    def mask(options: re.Match[str]) -> str:
        text = options[0]
        if COMMENT_RE.search(text) or not PNG_FORMAT_RE.search(text):
            return text
        return NUMERIC_SCALE_RE.sub(r"\1", text)

    return RENDER_OPTIONS_RE.sub(mask, line)


def patch_touches_motion(patch: str) -> bool:
    check = False
    for line in patch.splitlines():
        header = PATCH_FILE_RE.match(line)
        if header:
            check = code_target(header[1].strip())
        elif (
            check
            and line.startswith(("+", "-"))
            and MOTION_RE.search(without_png_export_scale(line[1:]))
        ):
            return True
    return False


def shell_tokens(line: str, lines: Iterator[str]) -> list[str]:
    """Read through quoted newlines, leaving heredoc bodies for the caller."""
    while True:
        lexer = shlex.shlex(line, posix=True, punctuation_chars=";&|<>")
        lexer.whitespace_split = True
        try:
            tokens = list(lexer)
            # Blank lines and comments can appear between pipeline stages.
            if tokens and tokens[-1] != "|":
                tokens.append(";")
            return tokens
        except ValueError as error:
            continuation = next(lines, None)
            if continuation is None:
                return []
            if str(error) == "No escaped character":
                line = line[:-1] + continuation
            else:
                line += "\n" + continuation


def editor_inputs(args: list[str]) -> tuple[list[str], list[str]]:
    """Return scripts for the output stream and any files written in place."""
    scripts: list[str] = []
    files: list[str] = []
    in_place = False
    remaining = iter(args)
    for arg in remaining:
        if arg == "--":
            files.extend(remaining)
            break
        if arg in {"-e", "--expression"}:
            scripts.append(next(remaining, ""))
        elif arg.startswith("-e"):
            scripts.append(arg[2:])
        elif arg.startswith("--expression="):
            scripts.append(arg.partition("=")[2])
        elif arg == "--in-place" or arg.startswith("--in-place=") or re.match(r"^-[a-z]*i", arg):
            in_place = True
            if arg.endswith("ie"):
                scripts.append(next(remaining, ""))
        elif arg and not arg.startswith("-"):
            files.append(arg)
    if not scripts and files:
        scripts.append(files.pop(0))
    return scripts, files if in_place else []


def shell_touches_motion(command: str) -> bool:
    """Pair each common shell write with its own input. Never execute the command."""
    lines = iter(command.splitlines())
    content: list[str] = []
    for line in lines:
        tokens = iter(shell_tokens(line, lines))
        words: list[str] = []
        targets: list[str] = []
        for token in tokens:
            if token == "<<<":
                content.append(next(tokens, ""))
            elif token == "<<":
                delimiter = next(tokens, "").removeprefix("-")
                for body in lines:
                    if body.lstrip("\t") == delimiter:
                        break
                    content.append(body)
            elif token in {">", ">>", "&>", "&>>"}:
                targets.append(next(tokens, ""))
            elif token in {";", "&&", "||", "|", "&"}:
                program = os.path.basename(words[0]) if words else ""
                args = words[1:]
                if program == "apply_patch":
                    if patch_touches_motion("\n".join([*args, *content])):
                        return True
                elif program == "tee":
                    targets.extend(arg for arg in args if not arg.startswith("-"))
                elif program in {"sed", "perl"}:
                    scripts, files = editor_inputs(args)
                    targets.extend(files)
                    content.extend(scripts)
                elif program in {"echo", "printf"}:
                    content.extend(arg.replace("\\n", "\n").replace("\\t", "\t") for arg in args)
                if any(map(code_target, targets)) and any(map(MOTION_RE.search, content)):
                    return True
                words.clear()
                targets.clear()
                if token != "|":
                    content.clear()
            else:
                words.append(token)
    return False


def touches_motion(tool_name: str, tool_input: object) -> bool:
    if tool_name not in EDIT_TOOLS and tool_name not in SHELL_TOOLS:
        return False
    if isinstance(tool_input, str):
        tool_input = {"input": tool_input}
    if not isinstance(tool_input, dict):
        return False
    if tool_name in SHELL_TOOLS:
        command = tool_input.get("cmd") or tool_input.get("command") or tool_input.get("input")
        if isinstance(command, list):
            argv = list(map(str, command))
            if (
                len(argv) >= 3
                and os.path.basename(argv[0]) in {"sh", "bash", "zsh"}
                and re.fullmatch(r"-[a-zA-Z]*c[a-zA-Z]*", argv[1])
            ):
                command = argv[2]
            else:
                command = shlex.join(argv)
        return isinstance(command, str) and shell_touches_motion(command)
    if tool_name in {"apply_patch", "functions.apply_patch"}:
        return any(
            patch_touches_motion(value) for value in tool_input.values() if isinstance(value, str)
        )
    path = tool_input.get("file_path") or tool_input.get("path") or "<unknown>"
    return code_target(str(path)) and any(
        MOTION_RE.search(str(tool_input.get(field, "")))
        for field in ("old_string", "new_string", "content", "edits", "input")
    )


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
    with contextlib.suppress(OSError):
        marker.write_text("reminded\n", encoding="utf-8")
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
