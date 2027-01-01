#!/usr/bin/env python3
"""Set up the skills a project lists on a Codex Cloud computer, and name any that don't work.

The list comes from a private repository when the environment has it, the same one a Mac uses.
Without it, only config/cloud-skills.txt is checked. A changed list needs no new publish, because
cloud-update.sh runs this at the start of every chat. It also prints the skills, since a chat
started from the command line gets none of them in its own list.
"""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import NamedTuple

TOOLING = Path(__file__).resolve().parents[1]
PROJECT_LISTS = "personal-workflows/scripts/skill_projects.py"
INTRO = """Your skills list can leave these out. When one fits the task, read its SKILL.md and use
it without waiting to be asked. The exceptions are any marked "named only" or "ask first", and a
strict process such as test-first work or a formal plan, which Patrick has to ask for."""


class Skills(NamedTuple):
    ready: dict[str, str]
    missing: list[str]
    left_out: list[str]


def project_list(workspace: Path) -> dict:
    """What this project should have, or nothing when no list covers it."""
    script = workspace / PROJECT_LISTS
    if not script.is_file():
        return {}
    result = subprocess.run(
        [sys.executable, str(script), "cloud", str(workspace)],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode:
        reason = (result.stderr.strip().splitlines() or ["no reason given"])[-1]
        raise RuntimeError(f"Couldn't read the project's skill list: {reason}")
    listed = json.loads(result.stdout)
    return listed if listed["projects"] else {}


def link(listed: dict, workspace: Path, home: Path) -> None:
    """Link each listed skill, and drop links this made before or that the list retires."""
    links = home / ".agents/skills"
    record = home / ".agents/cloud-skills.json"
    made = json.loads(record.read_text()) if record.is_file() else {}
    wanted = listed["skills"]
    for name in sorted({*made, *wanted, *listed.get("retired", [])}):
        path = links / name
        # Another checkout here can have its own copy of a listed skill. The list says which to use.
        target = str(path.readlink()) if path.is_symlink() else None
        ours = target and (target == made.get(name) or path.resolve().is_relative_to(workspace))
        if ours and (target != wanted.get(name) or not path.exists()):
            path.unlink()
    links.mkdir(parents=True, exist_ok=True)
    for name, source in wanted.items():
        path = links / name
        if not path.is_symlink() and not path.exists():
            path.symlink_to(source)
    if made != wanted:
        record.write_text(json.dumps(wanted, indent=2) + "\n")


def rules_mention(tooling: Path) -> set[str]:
    """Skills named in the shared rules' table of what to load."""
    rules = (tooling / "global/AGENTS.md").read_text().partition("\n## Load these")[2]
    table = [line for line in rules.partition("\n## ")[0].splitlines() if line.startswith("|")]
    return set(re.findall(r"`([a-z][a-z0-9-]+)`", "\n".join(table)))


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


def find(workspace: Path, home: Path, tooling: Path, listed: dict) -> Skills:
    """Check each link that setup made. A project's other skills can need approval or a Mac."""
    links = home / ".agents/skills"
    everyday = names(tooling / "config/cloud-skills.txt")
    ask_first = {
        name
        for path in workspace.glob("*/.agents/owner-approved-skills.txt")
        for name in names(path)
    }
    ready = {}
    expected = {name: tooling / ".agents/skills" / name for name in everyday}
    if listed:
        expected = {name: Path(source) for name, source in listed["skills"].items()}
    missing = set(expected) | set(listed.get("missing", []))
    sources = {path for path in workspace.glob("*/.agents/skills") if path.parents[1] != tooling}
    for folder in sorted(links.iterdir()) if links.is_dir() else []:
        if listed and folder.name not in expected:
            continue  # A leftover copy can't stand in for a skill the list couldn't find.
        try:
            text = (folder / "SKILL.md").read_text()
            settings = folder / "agents/openai.yaml"
            policy = settings.read_text() if settings.is_file() else ""
        except (OSError, UnicodeError):
            missing.add(folder.name)
            continue
        if not text.strip():
            missing.add(folder.name)
            continue
        source = folder.resolve()
        shared = source.is_relative_to(tooling.resolve())
        if folder.name in expected and source != expected[folder.name].resolve():
            continue  # Another skill has taken the name, so the listed one is missing.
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
    if listed:
        return Skills(ready, sorted(missing), sorted(set(listed["needsMac"]) - ready.keys()))
    beside = {doc.parent.name for source in sources for doc in source.glob("*/SKILL.md")}
    return Skills(ready, sorted(missing), sorted(beside - ready.keys() - missing))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", nargs="?", type=Path, default=Path("/workspace"))
    home = Path.home()
    workspace = parser.parse_args().workspace.resolve()
    listed = project_list(workspace)
    problems = listed.get("problems", [])
    mentioned = rules_mention(TOOLING) if listed else set()
    unknown: set[str] = set()
    if "knownSkills" in listed:
        # A project can also supply its own skills outside the shared groups.
        known = {*listed["knownSkills"], *listed["skills"], *listed["needsMac"], *listed["missing"]}
        unknown = mentioned - known
        for name in sorted(unknown):
            problems.append(f"Unknown skill in shared rules: {name}")
    if problems:
        pass  # Leave existing links alone until the configuration is fixed.
    elif listed:
        try:
            link(listed, workspace, home)
        except OSError as error:
            problems.append(f"Couldn't update the links: {error}")
    else:
        problems.append("No list covers this project, so this only checked the everyday skills")
    skills = find(workspace, home, TOOLING, listed)
    print(f"Skills ready: {len(skills.ready)}. Missing: {', '.join(skills.missing) or 'none'}.")
    for problem in problems:
        print(f"Problem: {problem}.")
    left_out = ", ".join(skills.left_out)
    if listed:
        print(f"Checked against the list for {', '.join(listed['projects'])}.")
        if left_out:
            print(f"Left out because they need a Mac: {left_out}.")
        unlisted = mentioned - unknown - {*skills.ready, *skills.missing, *skills.left_out}
        if unlisted:
            others = ", ".join(sorted(unlisted))
            if "knownSkills" in listed:
                print(f"Outside this project's enabled groups: {others}.")
            else:  # Older lists cannot distinguish an unknown skill from a disabled group.
                print(
                    f"The shared rules mention these, and this project doesn't list them: {others}."
                )
    elif left_out:
        print(f"Not set up here (new, or need approval or a Mac): {left_out}.")
    print(f"{INTRO}\nEach one is at {home}/.agents/skills/NAME/SKILL.md.")
    for line in skills.ready.values():
        print(f"- {line}")
    # cloud-update.sh fails on 1, like a crash. With 3 the chat can start, and knows what's missing.
    if listed and problems:
        return 1
    return 3 if skills.missing or problems else 0


if __name__ == "__main__":
    sys.exit(main())
