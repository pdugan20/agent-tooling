#!/usr/bin/env python3
"""Measure how much of Codex's skill list each project fills.

A new Codex chat gets a list of the skills it can use, with a description of each. The most room
Codex can give that list is 10,000 tokens, set by max_context_tokens under [skills] in
~/.codex/config.toml. It counts four characters as one token, so the limit here is 40,000
characters. Past that it shortens the longest descriptions.

  save              Update config/plugin-sizes.json from the plugins on this Mac
  report FOLDER...  Print, as JSON, how full the list is in each folder and Codex's own cap

project_skills.py uses the saved sizes, because CI can't see which plugins are installed.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SAVED = ROOT / "config/plugin-sizes.json"
STACKS = ROOT / "config/project-stacks.json"
LIMIT = 40_000
LONGEST_DESCRIPTION = 1_024
APP = Path(
    "/Applications/ChatGPT.app/Contents/Resources/codex-cli/CodexCLI.app/Contents/MacOS/codex"
)
# A project raises its own limit with this comment in .codex/config.toml. It must give a reason.
RAISED = re.compile(r"^#[ \t]*skill-list-limit[ \t]*=[ \t]*([\d_,]+)[ \t]+\S.*$", re.MULTILINE)
PLUGIN = re.compile(r"/plugins/cache/([^/]+)/([^/]+)/")
ROOT_LINE = re.compile(r"^- `(r\d+)` = `(.+)`$")
SKILL_LINE = re.compile(r"^- (.+?)(?:: .*)? \(file: ([^)]+)\)$")


def description(text: str) -> str:
    """A SKILL.md's description, as the single line Codex lists."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return ""
    found: list[str] = []
    reading = False
    for line in lines[1:]:
        if line.strip() == "---":
            break
        if reading and (not line.strip() or line[0] in " \t"):
            found.append(line.strip())
        elif reading:
            break
        elif line.startswith("description:"):
            reading = True
            found.append(line.partition(":")[2].strip())
    if found and re.fullmatch(r"[>|][+-]?\d?", found[0]):
        found = found[1:]
    value = " ".join(" ".join(found).split())
    if len(value) > 1 and value[0] == value[-1] and value[0] in "\"'":
        quote = value[0]
        value = value[1:-1].replace("''" if quote == "'" else '\\"', quote)
    return value[:LONGEST_DESCRIPTION]


def runs_only_when_named(policy: str) -> bool:
    return bool(re.search(r"^\s*allow_implicit_invocation:\s*false\b", policy, re.MULTILINE))


def line_size(name: str, about: str, path: str) -> int:
    return len(f"- {name}: {about} (file: {path})\n".encode())


def codex_list(folder: Path, turn_on: tuple[str, ...] = (), room: int | None = None) -> dict:
    """The skills a new chat in this folder would list, at their full length.

    room asks Codex for a list of up to that many tokens.
    """
    codex = shutil.which("codex") or str(APP)
    command = [codex]
    for plugin in turn_on:
        command += ["-c", f"plugins.{plugin}.enabled=true"]
    if room:
        command += ["-c", f"skills.max_context_tokens={room}"]
    result = subprocess.run(
        [*command, "debug", "prompt-input", "hi"],
        cwd=folder,
        capture_output=True,
        text=True,
        timeout=120,
        check=True,
    )
    parts = [
        part.get("text", "")
        for message in json.loads(result.stdout)
        for part in message.get("content") or []
        if isinstance(part, dict)
    ]
    block = re.search(
        r"<skills_instructions>(.*?)</skills_instructions>", "".join(parts), re.DOTALL
    )
    if not block:
        raise ValueError(f"Codex sent no skill list in {folder}")
    text = block.group(1).split("### How to use skills")[0]
    roots, skills = {}, []
    for line in text.splitlines():
        root = ROOT_LINE.match(line)
        skill = SKILL_LINE.match(line)
        if root:
            roots[root.group(1)] = (root.group(2), len(line.encode()) + 1)
        elif skill:
            alias, _, rest = skill.group(2).partition("/")
            file = Path(roots[alias][0] if alias in roots else f"/{alias}") / rest
            about = description(file.read_text(encoding="utf-8", errors="replace"))
            shown = len(line.encode()) + 1
            full = line_size(skill.group(1), about, skill.group(2))
            plugin = PLUGIN.search(f"{file}")
            skills.append(
                {
                    "name": skill.group(1),
                    "plugin": f"{plugin.group(2)}@{plugin.group(1)}" if plugin else None,
                    "path": str(file),
                    "size": full,
                    "shown": shown,
                    "shortened": shown < full,
                }
            )
    if not skills:
        raise ValueError(f"Codex listed no skills in {folder}")
    return {"skills": skills, "roots": list(roots.values())}


def project_sizes(picked: set[str], files: dict[str, str]) -> dict[str, int]:
    """What fills a project's list, from the saved plugin sizes and its own skill files."""
    saved = json.loads(SAVED.read_text(encoding="utf-8"))
    sizes = {"built-in skills": saved["always"]["characters"]}
    for name in picked & set(saved["plugins"]):
        sizes[name] = saved["plugins"][name]["characters"]
    own = 0
    for path, text in files.items():
        folder = path[: -len("SKILL.md")]
        if path.endswith("/SKILL.md") and not runs_only_when_named(
            files.get(f"{folder}agents/openai.yaml", "")
        ):
            name = Path(folder).name
            own += line_size(name, description(text), f"r10/{name}/SKILL.md")
    if own:
        sizes["this project's own skills"] = own + 80  # The line that says where they are.
    return sizes


def limit(config: str) -> int:
    raised = RAISED.search(config)
    return int(re.sub(r"\D", "", raised.group(1))) if raised else LIMIT


def plugin_sizes(listed: dict) -> dict[str, dict[str, int]]:
    """Add up each plugin's skills. Skills that load everywhere are under "always"."""
    sizes: dict[str, dict[str, int]] = {}

    def add(name: str, size: int, skills: int) -> None:
        entry = sizes.setdefault(name, {"skills": 0, "characters": 0})
        entry["characters"] += size
        entry["skills"] += skills

    for skill in listed["skills"]:
        add(skill["plugin"] or "always", skill["size"], 1)
    for path, size in listed["roots"]:
        plugin = PLUGIN.search(f"{path}/")
        add(f"{plugin.group(2)}@{plugin.group(1)}" if plugin else "always", size, 0)
    return sizes


def public_plugins() -> set[str]:
    stacks = json.loads(STACKS.read_text(encoding="utf-8"))
    names = {name for s in stacks["stacks"] for name in s["needs"] + s.get("also", [])}
    return names | set(stacks["everyProject"]) | set(stacks["extras"]) | set(stacks["names"])


def save() -> int:
    """Measure in an empty folder, where only plugins and built-in skills load."""
    known = public_plugins()
    with tempfile.TemporaryDirectory() as empty:
        sizes = plugin_sizes(codex_list(Path(empty), tuple(sorted(known))))
    missing = sorted(known - set(sizes))
    if missing:
        print(f"Not installed on this Mac: {', '.join(missing)}", file=sys.stderr)
        return 1
    always = sizes.pop("always")
    for name in [
        name for name in sizes if name.endswith(("@openai-primary-runtime", "@openai-bundled"))
    ]:
        if name not in known:
            entry = sizes.pop(name)
            always = {key: always[key] + entry[key] for key in always}
    data = {
        "purpose": "How much of Codex's skill list each plugin fills. skill_sizes.py writes it.",
        "always": always,
        "plugins": {name: sizes[name] for name in sorted(known)},
    }
    SAVED.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    print(f"Saved {len(known)} plugins")
    return 0


def account_plugins(folder: Path) -> tuple[str, ...]:
    """Plugins the app adds from the ChatGPT account when a folder keeps no list."""
    config = folder / ".codex/config.toml"
    if config.is_file() and "[plugins._default]" in config.read_text(encoding="utf-8"):
        return ()
    home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    market = "openai-curated-remote"
    return tuple(
        sorted(f"{path.name}@{market}" for path in home.glob(f"plugins/cache/{market}/*/"))
    )


def codex_cap() -> int | None:
    """The most characters Codex gives a skill list, found by asking for far more than its cap.

    It turns on every plugin on this Mac, so the list is always long enough to reach the cap.
    """
    home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    plugins = {
        f"{path.name}@{path.parent.name}"
        for path in home.glob("plugins/cache/*/*/")
        if path.parent.name not in ("openai-bundled", "openai-primary-runtime")
    }
    try:
        with tempfile.TemporaryDirectory() as empty:
            listed = codex_list(Path(empty), tuple(sorted(plugins)), room=10 * LIMIT)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    folders = sum(size for _, size in listed["roots"])
    if not any(skill["shortened"] for skill in listed["skills"]):
        # Everything fit, so the cap is at least this. That only says something past the limit.
        whole = folders + sum(skill["size"] for skill in listed["skills"])
        return whole if whole > LIMIT else None
    return folders + sum(skill["shown"] for skill in listed["skills"])


def report(folders: list[Path]) -> int:
    rows = []
    for folder in folders:
        try:
            listed = codex_list(folder, account_plugins(folder))
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            rows.append({"folder": str(folder), "error": type(error).__name__})
            continue
        sizes = plugin_sizes(listed)
        config = folder / ".codex/config.toml"
        rows.append(
            {
                "folder": str(folder),
                "skills": len(listed["skills"]),
                "characters": sum(entry["characters"] for entry in sizes.values()),
                "limit": limit(config.read_text(encoding="utf-8") if config.is_file() else ""),
                "shortened": sum(skill["shortened"] for skill in listed["skills"]),
                "plugins": sizes,
            }
        )
    print(json.dumps({"cap": codex_cap(), "projects": rows}, indent=2))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("save")
    commands.add_parser("report").add_argument("folders", type=Path, nargs="+")
    arguments = parser.parse_args()
    return save() if arguments.command == "save" else report(arguments.folders)


if __name__ == "__main__":
    sys.exit(main())
