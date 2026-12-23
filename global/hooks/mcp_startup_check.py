#!/usr/bin/env python3
"""SessionStart hook that warns when a managed MCP server last failed to start.

The Codex desktop app logs each MCP server's startup as
`mcp_server_startup_status_updated ... server=<name> status=<starting|ready|failed>`. A server
that fails leaves its tools out of the session and nothing tells the agent. That is how
MobileBuildMCP stayed broken in every desktop thread for weeks while agents fell back to raw
`xcodebuild` without saying so.

This hook reads the newest desktop logs, takes the latest ready or failed status for each
managed server that is switched on for the session's project, and adds a warning to the
session's context for any whose latest status is failed. Whether a server is switched on comes
from Codex's own effective configuration for the session's working directory
(`codex mcp list --json`), which layers a trusted project's `.codex/config.toml` over the global
entry. When the Codex CLI can't be found or run, the hook reads the nearest project
`.codex/config.toml` up to the repository root itself.

MobileBuildMCP is disabled globally and switched on per Apple project. In a repository with an
Xcode project or workspace where it is still off, the hook gives the block that switches it on,
unless the project turns it off on purpose. The block is complete, because Codex refuses to load
any settings when a project names a server without a command and the machine has no global entry.
The hook also gives the block when a project's own copy is incomplete or on another version.

It stays silent otherwise, and it never fails a session: missing logs or any error produce no
output.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "config/codex-mcp-servers.json"
LOG_ROOT = Path.home() / "Library/Logs/com.openai.codex"
CODEX_CONFIG = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex") / "config.toml"
APPLE_SERVER = "mobilebuildmcp"
APPLE_PROJECT_PATTERNS = ("*.xcodeproj", "*.xcworkspace", "*/*.xcodeproj", "*/*.xcworkspace")
CODEX_CANDIDATES = (
    Path.home() / ".local/bin/codex",
    Path(
        "/Applications/ChatGPT.app/Contents/Resources/codex-cli/CodexCLI.app/Contents/MacOS/codex"
    ),
)
CODEX_TIMEOUT_SECONDS = 5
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
    files at once and file order says nothing about which start came last. Lines are filtered
    as bytes before parsing: every thread logs every server's startup, so the logs hold far
    more status lines than the managed servers produce.
    """

    marker = b"mcp_server_startup_status_updated"
    tags = [f" server={name} ".encode() for name in servers]
    statuses: dict[str, tuple[str, str, str]] = {}
    for log in logs:
        try:
            with log.open("rb") as stream:
                lines = [raw for raw in stream if marker in raw and any(tag in raw for tag in tags)]
        except OSError:
            continue
        for raw in lines:
            match = STATUS_RE.match(raw.decode("utf-8", errors="replace"))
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


def codex_binary() -> str | None:
    found = shutil.which("codex")
    if found:
        return found
    for candidate in CODEX_CANDIDATES:
        if candidate.is_file():
            return str(candidate)
    return None


def codex_effective_config(cwd: Path) -> dict[str, bool] | None:
    """Ask Codex which MCP servers are enabled for a working directory, or None if it can't say."""

    binary = codex_binary()
    if not binary:
        return None
    try:
        result = subprocess.run(
            [binary, "mcp", "list", "--json"],
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=CODEX_TIMEOUT_SECONDS,
            check=True,
        )
        servers = json.loads(result.stdout)
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    if not isinstance(servers, list):
        return None
    return {
        server["name"]: server.get("enabled") is True
        for server in servers
        if isinstance(server, dict) and isinstance(server.get("name"), str)
    }


def repository_root(cwd: Path) -> Path:
    for directory in (cwd, *cwd.parents):
        if (directory / ".git").exists():
            return directory
    return cwd


def dotted_key(text: str) -> str:
    return ".".join(part.strip().strip("\"'") for part in text.split("."))


def toml_enabled(text: str, name: str) -> bool | None:
    """Read a server's `enabled` value from TOML text without a TOML library.

    The hook may run under the system Python 3.9, which has no `tomllib`. This covers the forms
    a config uses in practice: a `[mcp_servers.<name>]` table, dotted keys under `[mcp_servers]` or
    at the top level, and an inline table.
    """

    server_key = f"mcp_servers.{name}"
    table = ""
    for line in text.splitlines():
        stripped = line.split("#", 1)[0].strip()
        if stripped.startswith("[["):
            table = "[[array]]"
            continue
        if stripped.startswith("["):
            table = dotted_key(stripped.strip("[]"))
            continue
        key, separator, value = stripped.partition("=")
        if not separator:
            continue
        full_key = dotted_key(f"{table}.{key}" if table else key)
        value = value.strip()
        if full_key == f"{server_key}.enabled" and value in ("true", "false"):
            return value == "true"
        if full_key == server_key and value.startswith("{"):
            inline = re.search(r"\benabled\s*=\s*(true|false)\b", value)
            if inline:
                return inline.group(1) == "true"
    return None


def project_switch(cwd: Path, name: str) -> tuple[bool, Path] | None:
    """Return the nearest project config's `enabled` value for a server and that file, or None."""

    root = repository_root(cwd)
    for directory in (cwd, *cwd.parents):
        config = directory / ".codex/config.toml"
        if config.is_file():
            try:
                value = toml_enabled(config.read_text(encoding="utf-8"), name)
            except (OSError, UnicodeDecodeError):
                value = None
            if value is not None:
                return value, config
        if directory == root:
            break
    return None


def is_apple_project(cwd: Path) -> bool:
    root = repository_root(cwd)
    return any(next(root.glob(pattern), None) for pattern in APPLE_PROJECT_PATTERNS)


def project_block(spec: dict) -> str:
    """Return the complete project config block for the Apple server.

    A login shell finds `npx` on any Mac, so the block names no path from one machine.
    """

    command = "exec " + shlex.join([spec.get("command", ""), *spec.get("args", [])])
    lines = [
        f"[mcp_servers.{APPLE_SERVER}]",
        'command = "/bin/zsh"',
        f"args = {json.dumps(['-lc', command])}",
        "enabled = true",
    ]
    for key in ("startup_timeout_sec", "tool_timeout_sec"):
        if key in spec:
            lines.append(f"{key} = {spec[key]}")
    if spec.get("env"):
        lines += ["", f"[mcp_servers.{APPLE_SERVER}.env]"]
        lines += [f"{key} = {json.dumps(value)}" for key, value in spec["env"].items()]
    return "\n".join(lines)


def server_settings(text: str, name: str) -> str:
    """Return only a server's own lines from TOML text, without comments."""

    server_key = f"mcp_servers.{name}"
    table = ""
    lines = []
    for line in text.splitlines():
        stripped = line.split("#", 1)[0].strip()
        if stripped.startswith("["):
            table = dotted_key(stripped.strip("[]"))
            continue
        key = stripped.partition("=")[0]
        full_key = dotted_key(f"{table}.{key}" if table else key)
        if f"{full_key}.".startswith(f"{server_key}."):
            lines.append(stripped)
    return "\n".join(lines)


def block_problem(text: str, spec: dict) -> str | None:
    """Say what is wrong with a project's copy of the block, or None when it is fine."""

    package = next((arg for arg in spec.get("args", []) if "@" in arg), None)
    if package is None:
        return None
    settings = server_settings(text, APPLE_SERVER)
    if not re.search(r"\bcommand\s*=", settings):
        return (
            "has no command, so Codex loads no settings at all on a machine without the shared "
            "setup, such as a cloud environment"
        )
    name = package.rsplit("@", 1)[0]
    pinned = re.findall(rf"{re.escape(name)}@[\w.+-]+", settings)
    if pinned and package not in pinned:
        return "pins a different version from the shared setup"
    return None


def default_branch_config_text(config: Path) -> str | None:
    """Read the config from the fetched default branch, or None when git can't."""

    try:
        result = subprocess.run(
            ["git", "show", "origin/HEAD:./.codex/config.toml"],
            cwd=config.parent.parent,
            capture_output=True,
            text=True,
            timeout=CODEX_TIMEOUT_SECONDS,
            check=True,
        )
    except (OSError, subprocess.SubprocessError, UnicodeDecodeError):
        return None
    return result.stdout


def apple_switch_hint(root: Path, spec: dict) -> str:
    return (
        f"This repository ({root}) has an Xcode project, and MobileBuildMCP is switched off "
        "here, so its Apple build and Simulator tools aren't loaded. If this session involves "
        "Apple builds, tests, or Simulator work, switch it on by adding this whole block to "
        "`.codex/config.toml` at the repository root. Commit it the way that repository normally "
        "takes changes, and tell Patrick the tools load in a new session.\n\n"
        f"```toml\n{project_block(spec)}\n```"
    )


def block_warning(config: Path, spec: dict, problem: str) -> str:
    return (
        f"The `mobilebuildmcp` block in {config} {problem}. Tell Patrick, and "
        "when he wants it fixed, replace the block with this one.\n\n"
        f"```toml\n{project_block(spec)}\n```"
    )


def project_trusted(codex_config: Path, folders: list[Path]) -> bool:
    """Return whether Codex's user config marks one of these exact folders trusted."""

    try:
        text = codex_config.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return False
    paths = {str(folder.resolve()) for folder in folders}
    table = None
    for line in text.splitlines():
        stripped = line.split("#", 1)[0].strip()
        if stripped.startswith("["):
            header = re.match(r'^\[projects\."(.+)"\]$', stripped)
            table = header.group(1) if header else None
            continue
        if table in paths and re.match(r'^trust_level\s*=\s*"trusted"$', stripped):
            return True
    return False


def ignored_switch_warning(root: Path, names: list[str], trusted: bool) -> str:
    listed = ", ".join(f"`{name}`" for name in names)
    if trusted:
        return (
            f"This repository's `.codex/config.toml` switches on {listed}, but Codex reports it "
            f"off even though {root} is trusted, so those tools aren't loaded. Another layer of "
            "Codex configuration, such as a managed setting, is overriding the project file. Tell "
            "Patrick before relying on those tools, and don't fall back to other tools without "
            "saying so."
        )
    return (
        f"This repository's `.codex/config.toml` switches on {listed}, but Codex isn't "
        "applying it, so those tools aren't loaded. Codex reads a project's config only when "
        "that project's own folder is trusted, and trust on a parent folder doesn't carry over. "
        "Tell Patrick to trust "
        f'{root} in Codex (a `[projects."{root}"]` table with `trust_level = "trusted"` in '
        "`~/.codex/config.toml`), and that the tools load in a new session."
    )


def check(
    manifest: Path = MANIFEST,
    log_root: Path = LOG_ROOT,
    cwd: Path | None = None,
    effective_config: Callable[[Path], dict[str, bool] | None] = codex_effective_config,
    codex_config: Path = CODEX_CONFIG,
) -> str | None:
    specs = json.loads(manifest.read_text(encoding="utf-8"))
    cwd = cwd or Path.cwd()
    effective = effective_config(cwd)
    switches = {name: project_switch(cwd, name) for name in specs}
    project_switches = {name: switch and switch[0] for name, switch in switches.items()}
    enabled = {}
    for name, spec in specs.items():
        if effective is not None:
            # A server missing from Codex's inventory isn't registered here, so it is off.
            enabled[name] = effective.get(name, False)
            continue
        override = project_switches[name]
        enabled[name] = spec.get("enabled", True) if override is None else override
    # A server that is off here never logs a newer status, so an old failure would warn forever.
    servers = {name for name, on in enabled.items() if on}
    statuses = latest_statuses(recent_logs(log_root), servers) if servers else {}
    failures = {name: value for name, value in statuses.items() if value[0] == "failed"}
    parts = [warning(failures)] if failures else []
    # A project file that sets a server on while Codex reports it off is being ignored, usually
    # because the project folder isn't trusted.
    ignored = sorted(name for name, on in enabled.items() if not on and project_switches[name])
    if ignored:
        root = repository_root(cwd)
        trusted = project_trusted(codex_config, [cwd, root])
        parts.append(ignored_switch_warning(root, ignored, trusted))
    if (
        APPLE_SERVER in specs
        and project_switches[APPLE_SERVER] is None
        and not enabled[APPLE_SERVER]
        and is_apple_project(cwd)
    ):
        parts.append(apple_switch_hint(repository_root(cwd), specs[APPLE_SERVER]))
    switch = switches.get(APPLE_SERVER)
    if switch and switch[0]:
        spec, config = specs[APPLE_SERVER], switch[1]
        problem = block_problem(config.read_text(encoding="utf-8"), spec)
        merged = default_branch_config_text(config) if problem else None
        # An older branch picks the fix up when it's updated, so it needs no warning.
        fixed = merged is not None and block_problem(merged, spec) is None
        if problem and not fixed:
            parts.append(block_warning(config, spec, problem))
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
