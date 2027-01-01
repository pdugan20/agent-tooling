#!/usr/bin/env python3
"""List the skills on a Codex Cloud computer and name any that are missing.

A chat's own skills list can leave these out. One started from the command line gets none of them,
so cloud-update.sh prints this list at the start of every chat.
"""

import argparse
import re
import sys
from pathlib import Path

TOOLING = Path(__file__).resolve().parents[1]
INTRO = """Your skills list can leave these out. When one fits the task, read its SKILL.md and use
it without waiting to be asked. Use one marked "named only" when the user names it."""


def description(text: str) -> str:
    """Return the description from a SKILL.md's front matter on one line."""
    front = re.match(r"---\n(.*?)\n---", text, re.S)
    found = front and re.search(r"^description:[ \t]*(.*(?:\n[ \t]+.*)*)", front[1], re.M)
    if not found:
        return "no description"
    value = " ".join(found[1].split())
    return re.sub(r"^[>|][+-]?\s+", "", value).strip("\"'")


def named_only(folder: Path, text: str) -> bool:
    """Say whether the skill asks to be used only when someone names it."""
    if re.search(r"^disable-model-invocation:\s*true\b", text, re.M):
        return True
    settings = folder / "agents/openai.yaml"
    return settings.is_file() and bool(
        re.search(r"allow_implicit_invocation:\s*false\b", settings.read_text())
    )


def find(
    workspace: Path, home: Path, tooling: Path
) -> tuple[dict[str, Path], list[str], list[str]]:
    """Return working skills by name, names that should open but don't, and ones left out.

    A left-out skill sits beside an installed one in another checkout. It can be new, or excluded.
    """
    links = home / ".agents/skills"
    names = (tooling / "config/cloud-skills.txt").read_text().splitlines()
    missing = {name for name in names if name and not name.startswith("#")}
    found = {}
    for folder in sorted(links.iterdir()) if links.is_dir() else []:
        if (folder / "SKILL.md").is_file():
            found[folder.name] = folder
        elif folder.is_symlink():
            missing.add(folder.name)
    # A chat starts above every checkout, so it doesn't find a project's own skills either.
    for doc in sorted(workspace.glob("*/.agents/skills/*/SKILL.md")):
        if doc.parents[3].resolve() != tooling.resolve():
            found.setdefault(doc.parent.name, doc.parent)
    beside = {
        doc.parent.name
        for source in {folder.resolve().parent for folder in found.values()}
        if not source.is_relative_to(tooling.resolve())
        for doc in source.glob("*/SKILL.md")
    }
    return found, sorted(missing - found.keys()), sorted(beside - found.keys() - missing)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", nargs="?", type=Path, default=Path("/workspace"))
    found, missing, left_out = find(parser.parse_args().workspace, Path.home(), TOOLING)
    print(f"Skills ready: {len(found)}. Missing: {', '.join(missing) or 'none'}.")
    if left_out:
        print(f"Not installed here, on purpose or because they're new: {', '.join(left_out)}.")
    print(INTRO)
    for name, folder in sorted(found.items()):
        text = (folder / "SKILL.md").read_text()
        summary = description(text)
        if len(summary) > 240:
            summary = summary[:240].rsplit(" ", 1)[0] + "…"
        note = " (named only)" if named_only(folder, text) else ""
        print(f"- {name}{note}: {summary} [{folder}]")
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
