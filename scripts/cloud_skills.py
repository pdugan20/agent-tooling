#!/usr/bin/env python3
"""List the skills set up on a Codex Cloud computer and name any that don't work.

A chat's own skills list can leave these out. One started from the command line gets none of them,
so cloud-update.sh prints this list at the start of every chat.
"""

import argparse
import re
import sys
from pathlib import Path
from typing import NamedTuple

TOOLING = Path(__file__).resolve().parents[1]
INTRO = """Your skills list can leave these out. When one fits the task, read its SKILL.md and use
it without waiting to be asked. The exceptions are any marked "named only" or "ask first", and a
strict process such as test-first work or a formal plan, which Patrick has to ask for."""


class Skills(NamedTuple):
    ready: dict[str, str]
    missing: list[str]
    left_out: list[str]


def names(path: Path) -> set[str]:
    """Read the first word of each line, without comments."""
    lines = (line.partition("#")[0].split() for line in path.read_text().splitlines())
    return {words[0] for words in lines if words}


def description(text: str) -> str:
    """Return the description from a SKILL.md's front matter on one line, shortened."""
    front = re.match(r"---\n(.*?)\n---", text, re.S)
    found = front and re.search(r"^description:[ \t]*(.*(?:\n[ \t]+.*)*)", front[1], re.M)
    if not found:
        return "no description"
    value = re.sub(r"^[>|][+-]?\s+", "", " ".join(found[1].split())).strip("\"'")
    return value if len(value) <= 240 else value[:240].rsplit(" ", 1)[0] + "…"


def find(workspace: Path, home: Path, tooling: Path) -> Skills:
    """Check each link that setup made. A project's other skills can need approval or a Mac."""
    links = home / ".agents/skills"
    everyday = names(tooling / "config/cloud-skills.txt")
    ask_first = {
        name
        for path in workspace.glob("*/.agents/owner-approved-skills.txt")
        for name in names(path)
    }
    ready = {}
    missing = set(everyday)
    sources = {path for path in workspace.glob("*/.agents/skills") if path.parents[1] != tooling}
    for folder in sorted(links.iterdir()) if links.is_dir() else []:
        try:
            text = (folder / "SKILL.md").read_text()
            settings = folder / "agents/openai.yaml"
            policy = settings.read_text() if settings.is_file() else ""
        except (OSError, UnicodeError):
            missing.add(folder.name)
            continue
        source = folder.resolve()
        shared = source.is_relative_to(tooling.resolve())
        expected = tooling.resolve() / ".agents/skills" / folder.name
        if folder.name in everyday and source != expected:
            continue  # Another skill has taken the name, so the everyday one is missing.
        missing.discard(folder.name)
        if not shared:
            sources.add(source.parent)
        limits = []
        if re.search(r"allow_implicit_invocation:\s*false\b", policy):
            limits.append("named only")
        if folder.name in ask_first:
            limits.append("ask first")
        note = f" ({', '.join(limits)})" if limits else ""
        ready[folder.name] = f"{folder.name}{note}: {description(text)}"
    beside = {doc.parent.name for source in sources for doc in source.glob("*/SKILL.md")}
    return Skills(ready, sorted(missing), sorted(beside - ready.keys() - missing))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", nargs="?", type=Path, default=Path("/workspace"))
    home = Path.home()
    skills = find(parser.parse_args().workspace.resolve(), home, TOOLING)
    print(f"Skills ready: {len(skills.ready)}. Missing: {', '.join(skills.missing) or 'none'}.")
    if skills.left_out:
        print(f"Not set up here (new, or need approval or a Mac): {', '.join(skills.left_out)}.")
    print(f"{INTRO}\nEach one is at {home}/.agents/skills/NAME/SKILL.md.")
    for line in skills.ready.values():
        print(f"- {line}")
    # A crash exits with 1, so a missing skill needs its own code.
    return 3 if skills.missing else 0


if __name__ == "__main__":
    sys.exit(main())
