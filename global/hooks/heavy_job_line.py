#!/usr/bin/env python3
"""PreToolUse hook that puts an agent's heavy jobs in this machine's waiting line.

Several chats can run on one machine. On January 1, 2027 a landing check and a test run overlapped,
the load reached 185, and tests timed out without a real bug. The private memory guard already has a
waiting line ("memory-guard run"), but joining it was only an instruction, and most commands didn't.

This runs before an agent's shell command. When a full test run, type check, lint or build starts
in it, the hook puts "memory-guard run" in front of that one program. The rest of the command stays
as it was, so a chat that tests and then waits for CI holds a place only while it tests. A check of
named files isn't heavy and starts right away.

It does nothing on a machine without the memory guard, and when anything is unclear the command runs
unchanged. It doesn't look inside quotes, command substitutions or anything after a here-document.

Codex documents rewriting a command with updatedInput: https://learn.chatgpt.com/docs/hooks
Checked January 1, 2027.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import sys
from pathlib import Path

SHELL_TOOLS = ("Bash", "exec_command", "shell", "shell_command", "functions.exec_command")
STATE = Path(
    os.environ.get("MEMORY_GUARD_STATE")
    or Path.home() / ".codex/local/memory-guard/alert-state.json"
)
ASSIGNMENT = re.compile(r"[A-Za-z_]\w*\+?=")
# Shell words that come before the program they run.
BEFORE = {"time", "command", "exec", "nice", "nohup", "env", "!", "{", "if", "then", "else", "elif"}
BEFORE |= {"do", "while", "until"}
SOURCE_FILE = re.compile(r"[\w)\]*]\.(ts|tsx|js|jsx|mjs|cjs|mts|cts|py|go|swift)(:\d+)?$")
# Options whose value can look like a source file or a target.
VALUED = {"-c", "--config", "-p", "--project", "-C", "--dir", "--prefix", "--filter", "-F", "--cwd"}
VALUED |= {"--with", "--python", "--extra", "--group", "--package"}
QUICK = {"--help", "--version", "--watch", "watch", "-version", "-list"}
SCRIPTS = re.compile(r"(check|verify|typecheck|type-check|lint)$|(test|build)(:|$)")
TARGETS = re.compile(r"(lint|check|all)$|(test|build)(-|$)")


def programs(text: str) -> list[list[tuple[int, str]]]:
    """Each program in the command, as its words and where they start."""
    found: list[list[tuple[int, str]]] = [[]]
    word, start, i = "", -1, 0

    def end_word() -> None:
        nonlocal word, start
        if start >= 0:
            found[-1].append((start, word))
        word, start = "", -1

    while i < len(text):
        char = text[i]
        if char == "<" and text.startswith("<<", i) and not text.startswith("<<<", i):
            break
        if char == "#" and start < 0:
            i = text.find("\n", i)
            if i < 0:
                break
            continue
        if char in "'\"`" or text.startswith("$(", i):
            stop = closing(text, i)
            if stop < 0:
                return []
            start = i if start < 0 else start
            word += text[i : stop + 1].strip("'\"")
            i = stop + 1
            continue
        if char == "\\":
            if text[i + 1 : i + 2] != "\n":
                start = i if start < 0 else start
                word += text[i + 1 : i + 2]
            i += 2
            continue
        if char in "<>":
            # A redirect and its file aren't arguments.
            if word.isdigit():
                word, start = "", -1
            end_word()
            redirect = re.compile(r"[<>]+[&|]?\s*[^\s;|&()<>]*").match(text, i)
            i = redirect.end() if redirect else i + 1
            continue
        if char in ";|&()\n":
            end_word()
            found.append([])
        elif char.isspace():
            end_word()
        else:
            start = i if start < 0 else start
            word += char
        i += 1
    end_word()
    return [words for words in found if words]


def closing(text: str, i: int) -> int:
    """Where the quote or substitution that opens here ends, or -1."""
    if text[i] == "'":
        return text.find("'", i + 1)
    if text.startswith("$(", i):
        depth, i = 1, i + 2
        while i < len(text):
            if text[i] in "'\"":
                i = closing(text, i)
                if i < 0:
                    return -1
            elif text[i] == "\\":
                i += 1
            elif text[i] in "()":
                depth += 1 if text[i] == "(" else -1
                if not depth:
                    return i
            i += 1
        return -1
    mark, i = text[i], i + 1
    while i < len(text):
        if text[i] == "\\":
            i += 1
        elif text[i] == mark:
            return i
        elif mark == '"' and text.startswith("$(", i):
            i = closing(text, i)
            if i < 0:
                return -1
        i += 1
    return -1


def arguments(words: list[str]) -> list[str]:
    """The words that aren't options or an option's value."""
    kept, skip = [], False
    for word in words:
        if skip:
            skip = False
        elif word in VALUED:
            skip = True
        elif not word.startswith("-"):
            kept.append(word)
    return kept


def heavy(words: list[str]) -> bool:
    """Whether this program does a whole project's worth of work."""
    if not words or QUICK & set(words):
        return False
    path, rest = words[0], words[1:]
    program, given = os.path.basename(path), arguments(rest)
    first = given[0] if given else ""
    files = any(SOURCE_FILE.search(word) for word in given)
    after = lambda name: rest[rest.index(name) + 1 :]  # noqa: E731

    if program in ("bash", "sh", "zsh") and given:
        return heavy([first, *after(first)])
    if program in ("npx", "bunx") and given or program == "corepack" and given:
        return heavy([first, *after(first)])
    if program in ("uv", "poetry") and first == "run" and len(given) > 1:
        return heavy([given[1], *after(given[1])])
    if program in ("npm", "pnpm", "yarn", "bun") and given:
        if first in ("exec", "x", "dlx") and len(given) > 1:
            return heavy([given[1], *after(given[1])])
        script = given[1] if first == "run" and len(given) > 1 else first
        return not files and bool(SCRIPTS.match(script)) or heavy([script, *after(script)])
    if program == "tsc" and {"-v", "-w", "-h"} & set(rest):
        return False
    if program in ("vitest", "jest", "tsc", "tsgo", "tsgolint", "oxlint", "eslint", "pytest"):
        return not files
    if program == "playwright":
        return first == "test" and not files
    if program in ("next", "vite"):
        return first == "build"
    if program == "swift":
        return first in ("build", "test")
    if program == "xcodebuild":
        return not any(word.startswith("-show") for word in rest)
    if program == "golangci-lint":
        return first == "run"
    if program == "go":
        everything = len(given) < 2 or "..." in given[1]
        return first == "build" or first in ("test", "vet") and everything
    if program == "make":
        return any(TARGETS.match(word) for word in given)
    if re.fullmatch(r"python[\d.]*", program) and "-m" in rest:
        module = after("-m")
        if module[:1] == ["unittest"]:
            return len(module) == 1 or module[1] == "discover"
        return module[:1] == ["pytest"] and not files
    return bool(re.search(r"(^|/)scripts/check$|(^|/)ci-scripts-check\.sh$", path))


def rewrite(command: str, guard: str) -> str | None:
    """The command with its heavy programs in line, or None when nothing changes."""
    if "memory-guard" in command:
        return None
    places = []
    for words in programs(command):
        while words and (words[0][1] in BEFORE or ASSIGNMENT.match(words[0][1])):
            words = words[1:]
        if not words:
            continue
        place, names = words[0][0], [word for _, word in words]
        # Time spent waiting shouldn't count against a time limit, so join the line before it.
        if os.path.basename(names[0]) in ("timeout", "gtimeout"):
            names = arguments(names[1:])[1:]
        if heavy(names):
            places.append((place, " ".join([os.path.basename(names[0]), *names[1:3]])))
    for place, label in reversed(places):
        joined = f"{shlex.quote(guard)} run --label {shlex.quote(label[:60])} -- "
        command = command[:place] + joined + command[place:]
    return command if places else None


def guard_command() -> str | None:
    try:
        guard = json.loads(STATE.read_text()).get("command") or ""
    except (OSError, ValueError):
        return None
    return guard if os.access(guard, os.X_OK) else None


def main() -> int:
    try:
        event = json.load(sys.stdin)
        given = event.get("tool_input") or {}
        key = "command" if "command" in given else "cmd"
        command = given.get(key)
        guard = guard_command()
        if event.get("tool_name") not in SHELL_TOOLS or not isinstance(command, str) or not guard:
            return 0
        changed = rewrite(command, guard)
    except Exception:  # noqa: BLE001  A hook problem must never stop a command.
        return 0
    if changed:
        answer = {"hookEventName": "PreToolUse", "permissionDecision": "allow"}
        answer["updatedInput"] = {**given, key: changed}
        print(json.dumps({"hookSpecificOutput": answer}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
