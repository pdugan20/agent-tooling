#!/usr/bin/env python3
"""SessionStart hook that tells the agent when the machine is short on memory.

On a machine that runs memory-guard (see the account notes), a launchd job writes a state file
every five minutes with swap use, whether it is above the alert threshold, the listening dev
servers, the heavy jobs running and the current heavy-job limit. Each chat otherwise decides on
its own to start servers, Simulators and builds, and on December 15 a 24 GB Mac ran out of swap
because nothing told them the others were doing the same.

This hook reads that file and adds context only when something needs attention:

- swap use is at or above the alert threshold, with what is running and how to run heavy jobs
  through the shared limit;
- dev servers are already running from the session's checkout, so the agent can reuse one
  instead of starting another.

It stays silent on machines without the file, when the file is older than STALE_MINUTES, and
otherwise. It runs under the system Python 3.9 and never fails a session.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import sys
from pathlib import Path

STATE_PATH = Path(
    os.environ.get("MEMORY_GUARD_STATE")
    or Path.home() / ".codex/local/memory-guard/alert-state.json"
)
STALE_MINUTES = 20
MAX_SERVERS = 6
MAX_JOBS = 4


def repository_root(cwd: Path) -> Path:
    for directory in (cwd, *cwd.parents):
        if (directory / ".git").exists():
            return directory
    return cwd


def load_state(path: Path, now: dt.datetime) -> dict | None:
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
        checked = dt.datetime.fromisoformat(state["checked_at"])
    except (OSError, ValueError, KeyError, TypeError):
        return None
    if not isinstance(state, dict) or checked.tzinfo is None:
        return None
    if now - checked > dt.timedelta(minutes=STALE_MINUTES):
        return None
    return state


def size(mib: object) -> str:
    if not isinstance(mib, (int, float)):
        return "unknown size"
    return f"{mib / 1024:.1f} GB" if mib >= 1024 else f"{int(mib)} MB"


def home_relative(path: str) -> str:
    home = str(Path.home())
    return "~" + path[len(home) :] if path.startswith(home + "/") else path


def describe_jobs(jobs: dict) -> list[str]:
    described = []
    for job in jobs.get("wrapped") or []:
        cwd = home_relative(str(job.get("cwd", "")))
        described.append(f"{job.get('label', 'a job')} in {cwd}")
    for job in jobs.get("unwrapped") or []:
        label = str(job.get("label", "a process"))[:60]
        described.append(f"{label} ({size(job.get('memory_mib'))})")
    return described[:MAX_JOBS]


def pressure_context(state: dict) -> str:
    numbers = state.get("numbers") or {}
    swap = numbers.get("swap_used_gib")
    reasons = ", ".join(state.get("reasons") or []) or f"swap {swap} GB used"
    command = state.get("command") or "memory-guard"
    running = describe_jobs(state.get("heavy_jobs") or {})
    limit = state.get("heavy_job_limit")
    lines = [
        f"This machine is short on memory ({reasons}). Other chats share it.",
        "Before starting dev servers, Simulators, type checks, typed lint, test suites or large "
        "builds, stop the dev servers and Simulators you no longer need.",
        f"Run heavy jobs through `{command} run -- <command>`. It starts the job when there's room "
        "and otherwise waits, so let it wait and don't start the job another way."
        + (f" The limit is {limit} heavy job(s) at a time right now." if limit else ""),
    ]
    if running:
        lines.append("Heavy jobs running now: " + "; ".join(running) + ".")
    lines.append(f"`{command} servers` lists every dev server with its age and memory.")
    return "\n".join(lines)


def servers_context(state: dict, cwd: Path) -> str | None:
    root = repository_root(cwd).resolve()
    if root in (Path.home().resolve(), Path("/")):
        return None
    prefix = str(root)
    mine = []
    for server in state.get("servers") or []:
        server_cwd = str(server.get("cwd") or "")
        if server_cwd == prefix or server_cwd.startswith(prefix + "/"):
            mine.append(server)
    if not mine:
        return None
    described = []
    for server in mine[:MAX_SERVERS]:
        ports = ", ".join(str(port) for port in (server.get("ports") or [])) or "unknown port"
        age = server.get("age_hours")
        age_text = f"up {age:.0f} h" if isinstance(age, (int, float)) else "age unknown"
        described.append(f"port {ports} ({age_text}, {size(server.get('memory_mib'))})")
    more = f" and {len(mine) - MAX_SERVERS} more" if len(mine) > MAX_SERVERS else ""
    return (
        f"Dev servers are already running from this checkout ({home_relative(prefix)}): "
        + "; ".join(described)
        + more
        + ". Reuse one when it fits the task before starting another, and stop the ones you "
        "started when the work is done."
    )


def check(
    state_path: Path = STATE_PATH, cwd: Path | None = None, now: dt.datetime | None = None
) -> str | None:
    now = now or dt.datetime.now().astimezone()
    state = load_state(state_path, now)
    if state is None:
        return None
    parts = []
    if state.get("alerting"):
        parts.append(pressure_context(state))
    servers = servers_context(state, cwd or Path.cwd())
    if servers:
        parts.append(servers)
    return "\n\n".join(parts) or None


def session_cwd() -> Path:
    try:
        payload = json.load(sys.stdin)
    except (ValueError, OSError):
        return Path.cwd()
    cwd = payload.get("cwd") if isinstance(payload, dict) else None
    return Path(cwd) if isinstance(cwd, str) and cwd else Path.cwd()


def main() -> int:
    try:
        context = check(cwd=session_cwd())
        if context:
            output = {
                "hookSpecificOutput": {
                    "hookEventName": "SessionStart",
                    "additionalContext": context,
                }
            }
            sys.stdout.write(json.dumps(output) + "\n")
            sys.stdout.flush()
    except Exception:
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
