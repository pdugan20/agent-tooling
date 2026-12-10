#!/usr/bin/env python3
"""SessionStart hook that warns when a managed MCP server last failed to start.

The Codex desktop app logs each MCP server's startup as
`mcp_server_startup_status_updated ... server=<name> status=<starting|ready|failed>`. A server
that fails leaves its tools out of the session and nothing tells the agent. That is how
MobileBuildMCP stayed broken in every desktop thread for weeks while agents fell back to raw
`xcodebuild` without saying so.

This hook reads the newest desktop logs, takes the latest ready or failed status for each
server in agent-tooling's managed manifest, and adds a warning to the session's context for
any whose latest status is failed. It stays silent otherwise, and it never fails a session:
missing logs or any error produce no output.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "config/codex-mcp-servers.json"
LOG_ROOT = Path.home() / "Library/Logs/com.openai.codex"
MAX_LOG_DAYS = 3
MAX_ERROR_CHARS = 300
STATUS_RE = re.compile(
    r"^(?P<time>\S+) .*mcp_server_startup_status_updated "
    r"error=(?P<error>\"(?:[^\"\\]|\\.)*\"|null)"
    r".* server=(?P<server>\S+) status=(?P<status>\w+)"
)


def recent_logs(log_root: Path, days: int = MAX_LOG_DAYS) -> list[Path]:
    """Return the log files in the newest `YYYY/MM/DD` day directories."""

    day_dirs = sorted(log_root.glob("*/*/*"), reverse=True)[:days]
    return [log for day in day_dirs for log in day.glob("*.log")]


def latest_statuses(logs: list[Path], servers: set[str]) -> dict[str, tuple[str, str, str]]:
    """Map each managed server to its latest (status, time, error) among ready and failed.

    Events are compared by their own timestamps, because several threads write separate log
    files at once and file order says nothing about which start came last.
    """

    statuses: dict[str, tuple[str, str, str]] = {}
    for log in logs:
        try:
            with log.open(encoding="utf-8", errors="replace") as handle:
                lines = [line for line in handle if "mcp_server_startup_status_updated" in line]
        except OSError:
            continue
        for line in lines:
            match = STATUS_RE.match(line)
            if not match or match["server"] not in servers:
                continue
            if match["status"] not in ("ready", "failed"):
                continue
            previous = statuses.get(match["server"])
            if previous and previous[1] >= match["time"]:
                continue
            error = "" if match["error"] == "null" else json.loads(match["error"])
            statuses[match["server"]] = (match["status"], match["time"], error[:MAX_ERROR_CHARS])
    return statuses


def warning(failures: dict[str, tuple[str, str, str]]) -> str:
    lines = [
        "MCP startup problem: the most recent logged start of these managed servers failed. "
        "If their tools are missing from this session, that is why.",
    ]
    for server, (_, time, error) in sorted(failures.items()):
        lines.append(f"- `{server}` at {time}: {error or 'no error recorded'}")
    lines.append(
        "Tell Patrick before relying on those tools, and don't fall back to other tools without "
        "saying so. A registration problem is repaired by rerunning agent-tooling's "
        "`scripts/bootstrap.sh`, which takes effect in a new session."
    )
    return "\n".join(lines)


def check(manifest: Path = MANIFEST, log_root: Path = LOG_ROOT) -> str | None:
    specs = json.loads(manifest.read_text(encoding="utf-8"))
    # A disabled server never logs a newer status, so its last failure would warn forever.
    servers = {name for name, spec in specs.items() if spec.get("enabled", True)}
    statuses = latest_statuses(recent_logs(log_root), servers)
    failures = {name: value for name, value in statuses.items() if value[0] == "failed"}
    return warning(failures) if failures else None


def main() -> int:
    try:
        context = check()
    except Exception:
        return 0
    if context:
        print(
            json.dumps(
                {
                    "hookSpecificOutput": {
                        "hookEventName": "SessionStart",
                        "additionalContext": context,
                    }
                }
            )
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
