#!/usr/bin/env python3
"""SessionStart hook that keeps a Mac's shared rules, private notes and skills current.

The rules, notes and skills on each Mac come from Git checkouts. Nothing moved those forward, so a
chat could follow rules that were weeks old, and the installed skills could match an old checkout
and still pass their own check.

At the start of a chat, this moves this checkout and the ones listed in
`~/.codex/local/device-checkouts.txt` forward to their default branch. It never touches a checkout
with edits, with commits of its own or on another branch. It says so instead, and only when that
checkout is behind. Codex may have read the rules before this ran, so an update asks the chat to
read them again.

Installed skills are copies that running chats use. Old ones are replaced only when no other chat
has been active for a while.

It stays silent when everything is current, checks at most every 15 minutes, and never fails a
chat. It runs under the system Python 3.9. Cloud checkouts are moved forward by
scripts/cloud-update.sh instead.
"""

from __future__ import annotations

import fcntl
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CODEX_HOME = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
CHECK_EVERY = 15 * 60
QUIET_FOR = 15 * 60
WARN_AFTER = 24 * 60 * 60
RULES = ("global/AGENTS.md", "global/reference/")
# A change to one of these takes effect only after `npm run bootstrap`, which records its commit.
SETUP = (".agents/skills", "config", "scripts/bootstrap.sh", "scripts/configure-codex.py")
ENVIRONMENT = {
    **os.environ,
    "GIT_TERMINAL_PROMPT": "0",
    "GIT_SSH_COMMAND": "ssh -oBatchMode=yes -oConnectTimeout=4",
}


def git(repo: Path, *arguments: str) -> str:
    """Run git without the checkout's hooks or a password prompt."""
    command = ["git", "-C", str(repo), "-c", "core.hooksPath=/dev/null", *arguments]
    result = subprocess.run(
        command, capture_output=True, text=True, timeout=6, check=True, env=ENVIRONMENT
    )
    return result.stdout.strip()


def default_branch(repo: Path) -> str:
    try:
        return git(repo, "symbolic-ref", "--short", "refs/remotes/origin/HEAD").split("/", 1)[1]
    except subprocess.CalledProcessError:
        return "main"


def update(repo: Path) -> tuple[str, str]:
    """Move one checkout forward. Return a state and the detail to report."""
    if not (repo / ".git").exists():
        return "missing", ""
    branch = default_branch(repo)
    try:
        git(repo, "fetch", "--quiet", "origin", branch)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
        return "unreachable", ""
    remote = f"origin/{branch}"
    behind = git(repo, "rev-list", "--count", f"HEAD..{remote}")
    if behind == "0":
        return "current", ""
    if git(repo, "branch", "--show-current") != branch:
        return "blocked", f"{behind} commits behind and not on {branch}"
    if git(repo, "status", "--porcelain", "--untracked-files=no"):
        return "blocked", f"{behind} commits behind and has edits"
    if git(repo, "rev-list", "--count", f"{remote}..HEAD") != "0":
        return "blocked", f"{behind} commits behind and has commits of its own"
    before = git(repo, "rev-parse", "HEAD")
    try:
        git(repo, "merge", "--quiet", "--ff-only", remote)
    except subprocess.CalledProcessError:
        return "blocked", f"{behind} commits behind, and Git couldn't move it forward"
    return "updated", before


def checkouts() -> list[Path]:
    listed = CODEX_HOME / "local/device-checkouts.txt"
    lines = listed.read_text().splitlines() if listed.is_file() else []
    paths = [Path(line).expanduser() for line in lines if line.strip() and line[0] != "#"]
    return [ROOT, *(path for path in paths if path != ROOT)]


def update_checkouts(state: dict[str, float], now: float) -> list[str]:
    repos = checkouts()
    with ThreadPoolExecutor() as pool:
        results = dict(pool.map(lambda repo: (repo, update(repo)), repos))
    messages = []
    for repo, (result, detail) in results.items():
        if result == "missing":
            messages.append(f"{repo} isn't on this Mac, so its rules or skills are missing here.")
        elif result == "blocked":
            messages.append(f"{repo} is {detail}. Leave it alone and tell Patrick.")
    result, before = results[ROOT]
    if result == "updated" and git(ROOT, "diff", "--name-only", before, "HEAD", "--", *RULES):
        messages.append(
            f"The working agreement was just updated. Read {CODEX_HOME}/AGENTS.md again before you "
            "continue."
        )
    unreachable = [repo for repo, (result, _) in results.items() if result == "unreachable"]
    if len(unreachable) < len(results):
        state["reached"] = now
        messages += [
            f"{repo} couldn't be checked for updates. Tell Patrick if it needs a GitHub sign-in."
            for repo in unreachable
        ]
    elif now - state.get("reached", 0) > WARN_AFTER:
        # Offline. Say so only once it has lasted.
        messages.append(
            "This Mac hasn't been able to check for new rules and skills for over a day, so they "
            "may be old."
        )
    return messages


def setup_message() -> list[str]:
    """Report setup files that changed since bootstrap last ran on this Mac."""
    recorded = CODEX_HOME / "local/device-setup"
    if not recorded.is_file():
        return []
    try:
        if not git(ROOT, "diff", "--name-only", recorded.read_text().strip(), "HEAD", "--", *SETUP):
            return []
    except subprocess.CalledProcessError:
        pass
    return [
        f"This Mac's setup is older than {ROOT}. Run `npm run bootstrap` there when no other chat "
        "is working, then ask Patrick to approve any new hook with /hooks."
    ]


def others_active(session: str, now: float) -> bool:
    return any(
        now - path.stat().st_mtime < QUIET_FOR
        for path in (CODEX_HOME / "sessions").glob("*/*/*/*.jsonl")
        if not session or session not in path.name
    )


def skills_message(session: str, now: float) -> list[str]:
    """Report installed skill groups that are older than their source, or replace them."""
    installed = CODEX_HOME / "local/skill-groups/installed.json"
    if not installed.is_file():
        return []
    script = json.loads(installed.read_text())["script"]
    command = [sys.executable, script, "check"]
    check = subprocess.run(command, capture_output=True, text=True, timeout=8)
    lines = check.stdout.splitlines()
    if check.returncode and not lines:
        return [f"The installed skills couldn't be checked. Run `python3 {script} check`."]
    prefix = "Out of date: "
    old = [line.removeprefix(prefix) for line in lines if line.startswith(prefix)]
    old = [name for name in old if " " not in name]
    if not old:
        return []
    names = ", ".join(old)
    source = f"{CODEX_HOME}/local/skill-groups/sources/<skill>/SKILL.md"
    if others_active(session, now):
        return [f"These installed skill groups are old: {names}. Read a skill in them at {source}."]
    with (CODEX_HOME / "local/device-update.log").open("w") as log:
        command = [sys.executable, script, "refresh"]
        subprocess.Popen(command, stdout=log, stderr=log, start_new_session=True)
    return [
        f"These installed skill groups were old and are being replaced: {names}. For this chat, "
        f"read a skill in them at {source}."
    ]


def report(session: str) -> list[str]:
    local = CODEX_HOME / "local"
    local.mkdir(parents=True, exist_ok=True)
    saved = local / "device-update.json"
    with (local / "device-update.lock").open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return []
        now = time.time()
        state = json.loads(saved.read_text()) if saved.is_file() else {}
        if now - state.get("checked", 0) < CHECK_EVERY:
            return state.get("messages", [])
        messages = update_checkouts(state, now) + setup_message() + skills_message(session, now)
        # A chat that starts soon after sees what is still wrong, without another check.
        lasting = [line for line in messages if "just updated" not in line]
        saved.write_text(json.dumps({**state, "checked": now, "messages": lasting}))
        return messages


def main() -> int:
    try:
        session = str(json.load(sys.stdin).get("session_id") or "")
        messages = report(session)
    except Exception:
        return 0
    if messages:
        text = "Device check:\n" + "\n".join(f"- {line}" for line in messages)
        output = {"hookEventName": "SessionStart", "additionalContext": text}
        print(json.dumps({"hookSpecificOutput": output}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
