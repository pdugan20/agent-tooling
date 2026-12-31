#!/usr/bin/env python3
"""SessionStart hook that keeps a Mac's shared rules, private notes and skills current.

The rules, notes and skills on each Mac come from Git checkouts. Nothing moved those forward, so a
chat could follow rules that were weeks old, and the installed skills could match an old checkout
and still pass their own check.

At the start of a chat, this moves this checkout and the ones listed in
~/.codex/local/device-checkouts.txt forward to their default branch. A checkout with edits, commits
of its own or another branch stays as it is, and the chat hears about it only when it's behind.
Codex may have read the rules before this ran, so an update asks the chat to read them again.

Installed skills are copies that running chats use, so this never replaces them. It names the ones
that are old and where to read the current version. The weekly job replaces them.

It stays silent when everything is current, checks at most every 15 minutes, and never stops a
chat. It runs under the system Python 3.9. Cloud checkouts are moved forward by
scripts/cloud-update.sh instead.
"""

from __future__ import annotations

import fcntl
import json
import os
import shlex
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CODEX_HOME = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
LOCAL = CODEX_HOME / "local"
CHECK_EVERY = 15 * 60
WARN_AFTER = 24 * 60 * 60
# A chat that starts this soon after an update may have read the old rules.
REREAD_FOR = 2 * 60
WAIT_FOR_OTHER_CHAT = 10
RULES = ("global/AGENTS.md", "global/reference/")
# A change to one of these takes effect only after npm run bootstrap, which records its commit.
SETUP = (
    ".agents/skills",
    "config",
    "scripts/bootstrap.sh",
    "scripts/configure-codex.py",
    "scripts/link_xcode_skills.py",
)
ENVIRONMENT = {
    **os.environ,
    "GIT_TERMINAL_PROMPT": "0",
    "GIT_SSH_COMMAND": "ssh -oBatchMode=yes -oConnectTimeout=4",
}
FAILURES = (OSError, ValueError, subprocess.SubprocessError)


def git(repo: Path, *arguments: str) -> str:
    """Run git without the checkout's hooks or a password prompt."""
    command = ["git", "-C", str(repo), "-c", "core.hooksPath=/dev/null", *arguments]
    result = subprocess.run(
        command, capture_output=True, text=True, timeout=6, check=True, env=ENVIRONMENT
    )
    return result.stdout.strip()


def contains(repo: Path, commit: str) -> bool:
    try:
        git(repo, "merge-base", "--is-ancestor", commit, "HEAD")
        return True
    except subprocess.CalledProcessError:
        return False


def update(repo: Path) -> tuple[str, str]:
    """Move one checkout forward. Return a state and the detail to report."""
    if not (repo / ".git").exists():
        return "missing", ""
    try:
        # The first line is "ref: refs/heads/main<tab>HEAD" and the second starts with its commit.
        head, tip = git(repo, "ls-remote", "--symref", "origin", "HEAD").splitlines()[:2]
        branch = head.split()[1].split("refs/heads/", 1)[1]
        commit = tip.split()[0]
        if contains(repo, commit):
            return "current", ""
        refs = f"+refs/heads/{branch}:refs/remotes/origin/{branch}"
        git(repo, "fetch", "--quiet", "origin", refs)
    except (IndexError, *FAILURES):
        return "unreachable", ""
    try:
        if git(repo, "branch", "--show-current") != branch:
            return "blocked", f"not on {branch}"
        if git(repo, "status", "--porcelain"):
            return "blocked", "has edits or new files"
        if git(repo, "rev-list", "--count", f"origin/{branch}..HEAD") != "0":
            return "blocked", "has commits of its own"
        before = git(repo, "rev-parse", "HEAD")
        git(repo, "merge", "--quiet", "--ff-only", "--no-overwrite-ignore", f"origin/{branch}")
    except FAILURES:
        return "blocked", "couldn't be moved forward by Git"
    return "updated", before


def checkouts() -> list[Path]:
    """Return this checkout and the listed ones, once each. Relative paths are ignored."""
    listed = LOCAL / "device-checkouts.txt"
    lines = listed.read_text().splitlines() if listed.is_file() else []
    paths = [Path(line).expanduser() for line in lines]
    return list(dict.fromkeys([ROOT, *(path.resolve() for path in paths if path.is_absolute())]))


def update_checkouts(state: dict, now: float) -> list[str]:
    repos = checkouts()
    with ThreadPoolExecutor() as pool:
        results = dict(pool.map(lambda repo: (repo, update(repo)), repos))
    messages = []
    for repo, (result, detail) in results.items():
        if result == "missing":
            messages.append(f"{repo} isn't on this Mac, so its rules or skills are missing here.")
        elif result == "blocked":
            messages.append(
                f"{repo} is behind and {detail}, so it wasn't updated. Leave it alone and tell "
                "Patrick."
            )
    result, before = results[ROOT]
    if result == "updated" and git(ROOT, "diff", "--name-only", before, "HEAD", "--", *RULES):
        state["rules"] = now
    tried = {repo: result for repo, (result, _) in results.items() if result != "missing"}
    unreachable = [repo for repo, result in tried.items() if result == "unreachable"]
    if len(unreachable) < len(tried):
        state.pop("offline", None)
        messages += [
            f"{repo} couldn't be checked for updates. Tell Patrick if it needs a GitHub sign-in."
            for repo in unreachable
        ]
    elif now - state.setdefault("offline", now) > WARN_AFTER:
        messages.append(
            "This Mac hasn't been able to check for new rules and skills for over a day, so they "
            "may be old."
        )
    return messages


def recorded_setup() -> tuple[str, str]:
    """Return the commit and the Python that bootstrap last used here, or "" for each."""
    recorded = LOCAL / "device-setup"
    lines = recorded.read_text().splitlines() if recorded.is_file() else []
    commit, python = [*lines, "", ""][:2]
    return commit, python or sys.executable


def setup_message() -> list[str]:
    """Report setup files that changed since bootstrap last ran on this Mac."""
    commit, _ = recorded_setup()
    if not (LOCAL / "device-setup").is_file():
        return []
    if commit and not git(ROOT, "diff", "--name-only", commit, "HEAD", "--", *SETUP):
        return []
    return [
        f"This Mac's setup is older than {ROOT}. Run `npm run bootstrap` there when no other chat "
        "is working, then ask Patrick to approve any new hook with /hooks."
    ]


def skills_message() -> list[str]:
    """Report installed skill groups that are older than their source."""
    installed = LOCAL / "skill-groups/installed.json"
    if not installed.is_file():
        return []
    script = json.loads(installed.read_text())["script"]
    _, python = recorded_setup()
    check = subprocess.run([python, script, "check"], capture_output=True, text=True, timeout=8)
    if check.returncode == 0:
        return []
    prefix = "Out of date: "
    lines = check.stdout.splitlines()
    old = [line[len(prefix) :] for line in lines if line.startswith(prefix)]
    old = [name for name in old if " " not in name]
    messages = []
    if old:
        source = LOCAL / "skill-groups/sources/<skill>/SKILL.md"
        messages.append(
            f"These installed skill groups are old: {', '.join(old)}. Read a skill in them at "
            f"{source}. The weekly job replaces the installed copies."
        )
    if len(old) < len(lines) or not lines:
        messages.append(
            "The skill setup on this Mac needs attention. Run "
            f"`{shlex.join([python, script, 'check'])}` and tell Patrick what it says."
        )
    return messages


def attempt(name: str, check, *arguments) -> list[str]:
    """Run one check, so a failure in it can't hide what the others found."""
    try:
        return check(*arguments)
    except Exception as error:
        return [f"The check of {name} on this Mac failed ({type(error).__name__}). Tell Patrick."]


def load(saved: Path) -> dict:
    """Read the saved state. A damaged file counts as no state."""
    try:
        state = json.loads(saved.read_text())
        numbers = [state.get(key, 0) for key in ("checked", "rules", "offline")]
        valid = all(isinstance(number, (int, float)) for number in numbers)
        if valid and all(isinstance(line, str) for line in state["messages"]):
            return state
    except (OSError, ValueError, AttributeError, KeyError, TypeError):
        pass
    return {}


def lock(handle) -> bool:
    """Wait a short time for another chat that is already checking."""
    deadline = time.monotonic() + WAIT_FOR_OTHER_CHAT
    while True:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except BlockingIOError:
            if time.monotonic() > deadline:
                return False
            time.sleep(0.1)


def report() -> list[str]:
    LOCAL.mkdir(parents=True, exist_ok=True)
    saved = LOCAL / "device-update.json"
    reread = f"The working agreement was just updated. Read {CODEX_HOME}/AGENTS.md again first."
    with (LOCAL / "device-update.lock").open("w") as handle:
        if not lock(handle):
            return [
                "Another chat is still updating the working agreement. Wait 30 seconds, then read "
                f"{CODEX_HOME}/AGENTS.md again before you continue."
            ]
        now = time.time()
        state = load(saved)
        if not 0 <= now - state.get("checked", 0) < CHECK_EVERY:
            state["messages"] = [
                *attempt("rules and notes", update_checkouts, state, now),
                *attempt("setup", setup_message),
                *attempt("skills", skills_message),
            ]
            state["checked"] = now
            try:
                part = saved.with_name(saved.name + ".part")
                part.write_text(json.dumps(state))
                os.replace(part, saved)
            except OSError as error:
                failed = f"The device check couldn't save its result ({error}). Tell Patrick."
                state["messages"].append(failed)
        recent = now - state.get("rules", 0) < REREAD_FOR
        return [*([reread] if recent else []), *state["messages"]]


def main() -> int:
    try:
        messages = report()
    except Exception:
        return 0
    if messages:
        text = "Device check:\n" + "\n".join(f"- {line}" for line in messages)
        output = {"hookEventName": "SessionStart", "additionalContext": text}
        print(json.dumps({"hookSpecificOutput": output}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
