#!/usr/bin/env python3

"""Apply portable, non-secret Codex configuration fixes."""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import shutil
import sys
import tempfile
import tomllib
from pathlib import Path
from typing import Any

FALLBACK_LINE = 'project_doc_fallback_filenames = ["CLAUDE.md"]'
FALLBACK_RE = re.compile(r"^project_doc_fallback_filenames\s*=.*$", re.MULTILINE)
COMPUTER_USE_SECTION = "[mcp_servers.computer-use]"
RELATIVE_COMPUTER_USE_COMMAND = (
    "./Codex Computer Use.app/Contents/SharedSupport/"
    "SkyComputerUseClient.app/Contents/MacOS/SkyComputerUseClient"
)
COMPUTER_USE_SUFFIX = (
    "computer-use/Codex Computer Use.app/Contents/SharedSupport/"
    "SkyComputerUseClient.app/Contents/MacOS/SkyComputerUseClient"
)
PRODUCT_DESIGN_DISABLED_SKILLS = ("ideate", "index")
SKILL_CONFIG_HEADER = "[[skills.config]]"
MCP_NAME_RE = re.compile(r"^[A-Za-z0-9_-]+$")
# The desktop app starts MCP servers with a minimal PATH that lacks shell-managed tools such as
# nvm's node and npx, so a bare command fails with ENOENT before the server initializes.
MCP_SYSTEM_PATH = "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
MCP_ENV_KEY_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
MCP_TOOL_NAME_RE = re.compile(r"^[A-Za-z0-9_.-]+$")
# Checks an agent's git push against the branch's real base. See
# global/hooks/agent_push_scope.py. Codex skips a new or changed hook definition
# until it is reviewed and trusted in /hooks.
PUSH_SCOPE_HOOK = Path(__file__).resolve().parents[1] / "global/hooks/agent_push_scope.py"
PUSH_SCOPE_HOOK_MATCHER = r"^(Bash|exec_command|shell|shell_command|functions\.exec_command)$"
# Sends a reply back once when it mentions a pull request without the link pair
# from global/AGENTS.md. See global/hooks/pr_link_check.py. Stop takes no matcher.
PR_LINK_HOOK = Path(__file__).resolve().parents[1] / "global/hooks/pr_link_check.py"
# Hooks this setup used to install. It takes them out of the config.
RETIRED_HOOKS = (Path("motion_review.py"),)
MCP_STARTUP_HOOK = Path(__file__).resolve().parents[1] / "global/hooks/mcp_startup_check.py"
# Adds memory pressure and this checkout's running dev servers to a session's context on machines
# that run memory-guard, and tells a running chat about a new alert after its shell commands.
# See global/hooks/memory_pressure_check.py.
MEMORY_PRESSURE_HOOK = Path(__file__).resolve().parents[1] / "global/hooks/memory_pressure_check.py"
# Says when a project's skills or plugins are missing or wrong. See
# global/hooks/project_skills_check.py.
PROJECT_SKILLS_HOOK = Path(__file__).resolve().parents[1] / "global/hooks/project_skills_check.py"
# Keeps a Mac's shared rules, private notes and skills current. See
# global/hooks/device_update_check.py.
DEVICE_UPDATE_HOOK = Path(__file__).resolve().parents[1] / "global/hooks/device_update_check.py"
# Plugins that stay off except in a project that lists them. Codex installs the managed ones itself.
PROJECT_ONLY_PLUGINS = tuple(
    Path(__file__).resolve().parents[1] / "config" / name
    for name in ("codex-project-plugins.txt", "codex-managed-project-plugins.txt")
)
HOOK_TABLE_RE = re.compile(r"(?m)^\[\[?([^\]\n]+)\]\]?\s*$")


def _insert_root_fallback(text: str) -> str:
    """Ensure the fallback key is top-level rather than inside a TOML table."""

    try:
        parsed = tomllib.loads(text) if text.strip() else {}
    except tomllib.TOMLDecodeError as error:
        raise ValueError(f"Refusing to modify invalid TOML: {error}") from error

    if parsed.get("project_doc_fallback_filenames") == ["CLAUDE.md"]:
        return text

    lines = [line for line in text.splitlines() if not FALLBACK_RE.fullmatch(line)]
    table_index = next(
        (index for index, line in enumerate(lines) if line.lstrip().startswith("[")),
        len(lines),
    )
    lines[table_index:table_index] = [FALLBACK_LINE, ""]

    normalized = "\n".join(lines)
    normalized = re.sub(r"\n{3,}", "\n\n", normalized).strip()
    return f"{normalized}\n" if normalized else f"{FALLBACK_LINE}\n"


def _repair_computer_use_command(text: str, codex_home: Path) -> str:
    client = codex_home / COMPUTER_USE_SUFFIX
    if not os.access(client, os.X_OK):
        return text

    lines = text.splitlines()
    in_computer_use = False
    for index, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("["):
            in_computer_use = stripped == COMPUTER_USE_SECTION
            continue
        if not in_computer_use or not stripped.startswith("command"):
            continue

        match = re.fullmatch(r'command\s*=\s*"([^"]*)"\s*', stripped)
        if match and match.group(1) == RELATIVE_COMPUTER_USE_COMMAND:
            lines[index] = f"command = {json.dumps(str(client))}"
        break

    return "\n".join(lines) + "\n"


def _product_design_skill_paths(codex_home: Path) -> list[Path]:
    roots = (
        codex_home / "plugins/cache/openai-curated-remote/product-design",
        codex_home / ".tmp/plugins/plugins/product-design",
    )
    paths: set[Path] = set()
    for root in roots:
        if not root.exists():
            continue
        for skill_name in PRODUCT_DESIGN_DISABLED_SKILLS:
            paths.update(root.glob(f"*/skills/{skill_name}/SKILL.md"))
            direct = root / "skills" / skill_name / "SKILL.md"
            if direct.exists():
                paths.add(direct)
    return sorted(path.resolve() for path in paths)


def _disable_skill(text: str, path: Path) -> str:
    rendered_path = json.dumps(str(path))
    blocks = list(
        re.finditer(
            r"(?ms)^\[\[skills\.config\]\]\s*\n.*?(?=^\[|\Z)",
            text,
        )
    )
    for block in blocks:
        body = block.group(0)
        if not re.search(rf"(?m)^path\s*=\s*{re.escape(rendered_path)}\s*$", body):
            continue
        if re.search(r"(?m)^enabled\s*=", body):
            replacement = re.sub(r"(?m)^enabled\s*=.*$", "enabled = false", body, count=1)
        else:
            replacement = body.rstrip() + "\nenabled = false\n\n"
        return text[: block.start()] + replacement + text[block.end() :]

    suffix = "" if not text.strip() else "\n\n"
    return (
        text.rstrip() + suffix + f"{SKILL_CONFIG_HEADER}\npath = {rendered_path}\nenabled = false\n"
    )


def _disable_product_design_image_ideation(text: str, codex_home: Path) -> str:
    for path in _product_design_skill_paths(codex_home):
        text = _disable_skill(text, path)
    return text


def _render_mcp_server(name: str, spec: dict[str, Any]) -> str:
    if not MCP_NAME_RE.fullmatch(name):
        raise ValueError(f"Invalid managed MCP server name: {name}")

    command = spec.get("command")
    args = spec.get("args", [])
    env = spec.get("env", {})
    if not isinstance(command, str) or not command:
        raise ValueError(f"Managed MCP server {name} requires a command")
    if not isinstance(args, list) or not all(isinstance(item, str) for item in args):
        raise ValueError(f"Managed MCP server {name} args must be strings")
    if not isinstance(env, dict) or not all(
        isinstance(key, str) and MCP_ENV_KEY_RE.fullmatch(key) and isinstance(value, str)
        for key, value in env.items()
    ):
        raise ValueError(f"Managed MCP server {name} env must map safe keys to strings")

    lines = [
        f"[mcp_servers.{name}]",
        f"command = {json.dumps(command)}",
        f"args = {json.dumps(args)}",
        f"enabled = {'true' if spec.get('enabled', True) else 'false'}",
    ]
    if env:
        rendered_env = ", ".join(
            f"{key} = {json.dumps(value)}" for key, value in sorted(env.items())
        )
        lines.append(f"env = {{ {rendered_env} }}")
    for field in ("startup_timeout_sec", "tool_timeout_sec"):
        value = spec.get(field)
        if value is not None:
            if not isinstance(value, (int, float)) or isinstance(value, bool) or value <= 0:
                raise ValueError(f"Managed MCP server {name} {field} must be positive")
            lines.append(f"{field} = {value}")
    for field in ("enabled_tools", "disabled_tools"):
        tool_names = spec.get(field)
        if tool_names is None:
            continue
        if (
            not isinstance(tool_names, list)
            or not tool_names
            or not all(
                isinstance(item, str) and MCP_TOOL_NAME_RE.fullmatch(item) for item in tool_names
            )
            or len(set(tool_names)) != len(tool_names)
        ):
            raise ValueError(f"Managed MCP server {name} {field} must be unique tool names")
        lines.append(f"{field} = {json.dumps(tool_names)}")
    return "\n".join(lines) + "\n"


def _upsert_mcp_server(text: str, name: str, spec: dict[str, Any]) -> str:
    rendered = _render_mcp_server(name, spec)
    header = re.compile(rf"(?m)^\[mcp_servers\.{re.escape(name)}\]\s*$")
    match = header.search(text)
    if match is None:
        separator = "" if not text.strip() else "\n\n"
        return text.rstrip() + separator + rendered

    end = len(text)
    table_prefix = f"mcp_servers.{name}."
    for candidate in re.finditer(r"(?m)^\[\[?([^\]\n]+)\]\]?\s*$", text[match.end() :]):
        table_name = candidate.group(1)
        if table_name.startswith(table_prefix):
            continue
        end = match.end() + candidate.start()
        break

    prefix = text[: match.start()].rstrip()
    suffix = text[end:].lstrip("\n")
    parts = [part for part in (prefix, rendered.rstrip(), suffix.rstrip()) if part]
    return "\n\n".join(parts) + "\n"


def load_mcp_servers(path: Path) -> dict[str, dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not all(
        isinstance(name, str) and isinstance(spec, dict) for name, spec in data.items()
    ):
        raise ValueError("Managed MCP server manifest must be an object of server specs")
    return data


def resolve_mcp_commands(
    servers: dict[str, dict[str, Any]],
    search_path: str | None = None,
    configured: dict[str, Any] | None = None,
) -> dict[str, dict[str, Any]]:
    """Pin each bare MCP command to the absolute path this shell resolves.

    The resolved command's directory leads the server's PATH, so a launcher such as npx,
    whose shebang runs `env node`, finds its interpreter. A spec that already sets PATH keeps it.
    When this shell can't find the command, an existing pin for the same executable in the
    current config is kept, so rerunning setup from a shell without nvm doesn't undo it. With no
    pin either, the command stays bare with a warning and setup still completes.
    """

    configured = configured or {}
    resolved_servers = {}
    for name, spec in servers.items():
        command = spec.get("command")
        if not isinstance(command, str) or not command or os.path.isabs(command):
            resolved_servers[name] = spec
            continue
        resolved = shutil.which(command, path=search_path)
        if resolved is None:
            pinned = configured.get(name, {}).get("command")
            if (
                isinstance(pinned, str)
                and os.path.isabs(pinned)
                and os.path.basename(pinned) == command
                and os.access(pinned, os.X_OK)
            ):
                resolved = pinned
        if resolved is None:
            print(
                f"WARNING {command!r} is not on PATH, so the {name} MCP server won't start "
                "from the desktop app. Install it and rerun setup.",
                file=sys.stderr,
            )
            resolved_servers[name] = spec
            continue
        resolved = os.path.abspath(resolved)
        env = dict(spec.get("env", {}))
        env.setdefault("PATH", f"{os.path.dirname(resolved)}:{MCP_SYSTEM_PATH}")
        resolved_servers[name] = {**spec, "command": resolved, "env": env}
    return resolved_servers


def _render_push_scope_hook(hook_path: Path) -> str:
    command = f"python3 {shlex.quote(str(hook_path))}"
    return (
        "[[hooks.PreToolUse]]\n"
        f"matcher = {json.dumps(PUSH_SCOPE_HOOK_MATCHER)}\n\n"
        "[[hooks.PreToolUse.hooks]]\n"
        'type = "command"\n'
        f"command = {json.dumps(command)}\n"
        "timeout = 30\n"
        'statusMessage = "Checking agent push scope"\n'
    )


def _render_pr_link_hook(hook_path: Path) -> str:
    command = f"python3 {shlex.quote(str(hook_path))}"
    return (
        "[[hooks.Stop]]\n\n"
        "[[hooks.Stop.hooks]]\n"
        'type = "command"\n'
        f"command = {json.dumps(command)}\n"
        "timeout = 10\n"
        'statusMessage = "Checking pull request links"\n'
    )


def _upsert_hook(text: str, event: str, hook_path: Path, rendered: str) -> str:
    """Add or refresh one managed hook entry for an event, leaving other hooks alone."""

    entry_header = f"[[hooks.{event}]]"
    handler_table = f"hooks.{event}.hooks"
    headers = list(HOOK_TABLE_RE.finditer(text))
    for index, header in enumerate(headers):
        if header.group(0).strip() != entry_header:
            continue
        end = len(text)
        for following in headers[index + 1 :]:
            if following.group(1) != handler_table:
                end = following.start()
                break
        block = text[header.start() : end]
        if hook_path.name not in block:
            continue
        if block.count(f"[[{handler_table}]]") > 1:
            # Someone added other commands to this entry; repoint only the managed command.
            replacement = f"command = {json.dumps(f'python3 {shlex.quote(str(hook_path))}')}"
            line = re.search(
                rf"(?m)^command\s*=\s*\".*{re.escape(hook_path.name)}.*\"[ \t]*$", block
            )
            if line:
                block = block[: line.start()] + replacement + block[line.end() :]
            return text[: header.start()] + block + text[end:]
        prefix = text[: header.start()].rstrip()
        suffix = text[end:].lstrip("\n")
        parts = [part for part in (prefix, rendered.rstrip(), suffix.rstrip()) if part]
        return "\n\n".join(parts) + "\n"
    separator = "" if not text.strip() else "\n\n"
    return text.rstrip() + separator + rendered


def _follow_project_defaults(
    text: str, plugins: list[str], project_only: list[str] | None = None
) -> str:
    """Let a project's list decide which plugins load.

    Dropping "enabled = true" keeps a plugin on until a project turns it off. A project-only plugin
    gets "enabled = false" instead, so it stays off until a project turns it on.
    """
    headers = {f'[plugins."{plugin}"]': False for plugin in plugins}
    headers |= {f'[plugins."{plugin}"]': True for plugin in project_only or []}
    settings = tomllib.loads(text).get("plugins", {})
    kept = []
    turn_off = None
    for line in text.splitlines(keepends=True):
        if line.lstrip().startswith("["):
            header = line.split("#", 1)[0].strip()
            turn_off = headers.get(header)
            name = header.removeprefix('[plugins."').removesuffix('"]')
            if turn_off and "enabled" not in settings.get(name, {}):
                line = line.rstrip("\n") + "\nenabled = false\n"
        elif turn_off is not None and re.match(r"\s*enabled\s*=\s*true\b", line):
            if not turn_off:
                continue
            line = line.replace("true", "false", 1)
        kept.append(line)
    # An account plugin has no table of its own until someone changes its setting.
    missing = [plugin for plugin in project_only or [] if plugin not in settings]
    tables = "".join(f'\n[plugins."{plugin}"]\nenabled = false\n' for plugin in missing)
    return "".join(kept) + tables


def _remove_hook(text: str, event: str, hook_path: Path) -> str:
    """Remove a retired managed command for an event, leaving other commands alone."""

    entry_header, handler_header = f"[[hooks.{event}]]", f"[[hooks.{event}.hooks]]"
    headers = list(HOOK_TABLE_RE.finditer(text))
    starts = [header.start() for header in headers] + [len(text)]
    for index, header in enumerate(headers):
        if header.group(0).strip() != handler_header:
            continue
        if hook_path.name not in text[starts[index] : starts[index + 1]]:
            continue
        start = starts[index]
        alone = headers[index - 1].group(0).strip() == entry_header and (
            index + 1 == len(headers) or headers[index + 1].group(0).strip() != handler_header
        )
        if alone:
            start = starts[index - 1]
        parts = (text[:start].rstrip(), text[starts[index + 1] :].strip())
        return "\n\n".join(part for part in parts if part) + "\n"
    return text


def _upsert_push_scope_hook(text: str, hook_path: Path) -> str:
    return _upsert_hook(text, "PreToolUse", hook_path, _render_push_scope_hook(hook_path))


def _upsert_pr_link_hook(text: str, hook_path: Path) -> str:
    return _upsert_hook(text, "Stop", hook_path, _render_pr_link_hook(hook_path))


def _render_mcp_startup_hook(hook_path: Path) -> str:
    command = f"python3 {shlex.quote(str(hook_path))}"
    return (
        "[[hooks.SessionStart]]\n"
        'matcher = "startup|resume"\n\n'
        "[[hooks.SessionStart.hooks]]\n"
        'type = "command"\n'
        f"command = {json.dumps(command)}\n"
        "timeout = 10\n"
        'statusMessage = "Checking MCP server startup"\n'
    )


def _upsert_mcp_startup_hook(text: str, hook_path: Path) -> str:
    return _upsert_hook(text, "SessionStart", hook_path, _render_mcp_startup_hook(hook_path))


def _upsert_project_skills_hook(text: str, hook_path: Path) -> str:
    command = f"python3 {shlex.quote(str(hook_path))}"
    rendered = (
        "[[hooks.SessionStart]]\n"
        'matcher = "startup"\n\n'
        "[[hooks.SessionStart.hooks]]\n"
        'type = "command"\n'
        f"command = {json.dumps(command)}\n"
        "timeout = 10\n"
        'statusMessage = "Checking project skills"\n'
    )
    return _upsert_hook(text, "SessionStart", hook_path, rendered)


def _upsert_device_update_hook(text: str, hook_path: Path) -> str:
    command = f"python3 {shlex.quote(str(hook_path))}"
    rendered = (
        "[[hooks.SessionStart]]\n"
        'matcher = "startup"\n\n'
        "[[hooks.SessionStart.hooks]]\n"
        'type = "command"\n'
        f"command = {json.dumps(command)}\n"
        "timeout = 25\n"
        'statusMessage = "Checking for new rules and skills"\n'
    )
    return _upsert_hook(text, "SessionStart", hook_path, rendered)


def _render_memory_pressure_hooks(hook_path: Path) -> tuple[str, str]:
    command = f"python3 {shlex.quote(str(hook_path))}"
    session_start = (
        "[[hooks.SessionStart]]\n"
        'matcher = "startup|resume"\n\n'
        "[[hooks.SessionStart.hooks]]\n"
        'type = "command"\n'
        f"command = {json.dumps(command)}\n"
        "timeout = 5\n"
        'statusMessage = "Checking memory pressure"\n'
    )
    post_tool_use = (
        "[[hooks.PostToolUse]]\n"
        f"matcher = {json.dumps(PUSH_SCOPE_HOOK_MATCHER)}\n\n"
        "[[hooks.PostToolUse.hooks]]\n"
        'type = "command"\n'
        f"command = {json.dumps(command)}\n"
        "timeout = 5\n"
    )
    return session_start, post_tool_use


def _upsert_memory_pressure_hook(text: str, hook_path: Path) -> str:
    session_start, post_tool_use = _render_memory_pressure_hooks(hook_path)
    text = _upsert_hook(text, "SessionStart", hook_path, session_start)
    return _upsert_hook(text, "PostToolUse", hook_path, post_tool_use)


def update_config(
    text: str,
    home: Path,
    additional_disabled_skills: tuple[Path, ...] = (),
    managed_mcp_servers: dict[str, dict[str, Any]] | None = None,
    codex_home: Path | None = None,
    push_scope_hook: Path | None = None,
    pr_link_hook: Path | None = None,
    mcp_startup_hook: Path | None = None,
    memory_pressure_hook: Path | None = None,
    open_plugins: list[str] | None = None,
    project_skills_hook: Path | None = None,
    project_only_plugins: list[str] | None = None,
    device_update_hook: Path | None = None,
) -> str:
    """Return an updated config without changing secrets or runtime auth."""

    updated = _follow_project_defaults(
        _insert_root_fallback(text), open_plugins or [], project_only_plugins
    )
    selected_home = codex_home or home / ".codex"
    updated = _repair_computer_use_command(updated, selected_home)
    updated = _disable_product_design_image_ideation(updated, selected_home)
    for path in additional_disabled_skills:
        updated = _disable_skill(updated, path.resolve())
    for name, spec in sorted((managed_mcp_servers or {}).items()):
        updated = _upsert_mcp_server(updated, name, spec)
    if push_scope_hook is not None:
        updated = _upsert_push_scope_hook(updated, push_scope_hook)
    if pr_link_hook is not None:
        updated = _upsert_pr_link_hook(updated, pr_link_hook)
    for hook in RETIRED_HOOKS:
        for event in ("PostToolUse", "Stop"):
            updated = _remove_hook(updated, event, hook)
    if mcp_startup_hook is not None:
        updated = _upsert_mcp_startup_hook(updated, mcp_startup_hook)
    if memory_pressure_hook is not None:
        updated = _upsert_memory_pressure_hook(updated, memory_pressure_hook)
    if project_skills_hook is not None:
        updated = _upsert_project_skills_hook(updated, project_skills_hook)
    if device_update_hook is not None:
        updated = _upsert_device_update_hook(updated, device_update_hook)
    return updated


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--codex-home", type=Path)
    parser.add_argument("--home", type=Path, default=Path.home())
    parser.add_argument("--disable-skill", type=Path, action="append", default=[])
    parser.add_argument("--mcp-servers", type=Path)
    parser.add_argument("--plugins", type=Path, help="Plugins that a project's list can turn off.")
    args = parser.parse_args()

    args.config.parent.mkdir(parents=True, exist_ok=True)
    original = args.config.read_text() if args.config.exists() else ""
    managed_mcp_servers = None
    if args.mcp_servers:
        configured = tomllib.loads(original).get("mcp_servers", {})
        managed_mcp_servers = resolve_mcp_commands(
            load_mcp_servers(args.mcp_servers), configured=configured
        )
    updated = update_config(
        original,
        args.home,
        tuple(args.disable_skill),
        managed_mcp_servers,
        args.codex_home,
        PUSH_SCOPE_HOOK,
        PR_LINK_HOOK,
        MCP_STARTUP_HOOK,
        MEMORY_PRESSURE_HOOK,
        args.plugins.read_text().split() if args.plugins else [],
        PROJECT_SKILLS_HOOK,
        [name for path in PROJECT_ONLY_PLUGINS for name in path.read_text().split()]
        if args.plugins
        else [],
        DEVICE_UPDATE_HOOK,
    )
    if updated == original:
        return

    with tempfile.NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        dir=args.config.parent,
        prefix=f".{args.config.name}.",
        delete=False,
    ) as handle:
        handle.write(updated)
        temporary_path = Path(handle.name)
    os.replace(temporary_path, args.config)


if __name__ == "__main__":
    main()
