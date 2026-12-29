#!/usr/bin/env python3
"""Choose a project's skills and plugins, and report when they're missing or wrong.

A project's list lives in its .codex/config.toml, under [plugins]. Everything is off unless the
list turns it on. A plugin written there with "enabled = false" was turned down, so it isn't
suggested again. config/project-stacks.json says which plugins go with which stack.

  show    Print the stacks found, the current list, and what to add or drop
  write   Save the suggestions. --with adds a plugin and --without turns one down
  check   Print problems and exit 1 when a listed skill is missing. Used in CI. With --base, it
          also fails when a change makes a skill list that is over its limit longer

global/hooks/project_skills_check.py runs the same checks when a chat starts.
"""

from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import skill_sizes

ROOT = Path(__file__).resolve().parents[1]
STACKS = ROOT / "config/project-stacks.json"
MANAGED = ("config/codex-plugins.txt", "config/codex-project-plugins.txt")
CODEX_HOME = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
CONFIG = ".codex/config.toml"
SNAPSHOTS = "config/skill-snapshot-hashes.json"
GROUPS = "skill-groups"
COMMAND = f"python3 {ROOT}/scripts/project_skills.py"
TABLE = re.compile(r'^\[plugins\.(?:"([^"]+)"|(\w+))\]\s*(?:#.*)?$')
ENABLED = re.compile(r"^enabled\s*=\s*(true|false)\b")
PROJECT = re.compile(r'^\[projects\."(.+)"\]\s*(?:#.*)?$')


def git(root: Path, *arguments: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(root), *arguments], capture_output=True, text=True, check=False
    )
    return result.stdout if result.returncode == 0 else ""


def read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""


def plugin_settings(text: str) -> dict[str, bool]:
    """Read each [plugins.*] table's enabled value. Python 3.9 has no TOML reader."""
    settings: dict[str, bool] = {}
    name = None
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("["):
            table = TABLE.match(stripped)
            name = (table.group(1) or table.group(2)) if table else None
            continue
        value = ENABLED.match(stripped)
        if name and value:
            settings[name] = value.group(1) == "true"
    return settings


def set_plugin(text: str, name: str, on: bool) -> str | None:
    """Change a plugin's enabled value, or return None when the text has no table for it."""
    lines = text.splitlines()
    value = str(on).lower()
    header = None
    for index, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("["):
            if header is not None:
                break
            table = TABLE.match(stripped)
            if table and name in table.groups():
                header = index
        elif header is not None and ENABLED.match(stripped):
            lines[index] = re.sub(r"true|false", value, line, count=1)
            return "\n".join(lines) + "\n"
    if header is None:
        return None
    lines.insert(header + 1, f"enabled = {value}")
    return "\n".join(lines) + "\n"


class Project:
    def __init__(self, root: Path, stacks: dict) -> None:
        self.root = root
        self.stacks = stacks
        self.settings = plugin_settings(read(root / CONFIG))
        self.is_set_up = "_default" in self.settings
        self.picked = {name for name, on in self.settings.items() if on} - {"_default"}

    def files(self, ignore: bool = True) -> list[str]:
        listed = git(self.root, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
        ignored = set(self.stacks["ignoredFolders"])
        return [
            path
            for path in listed.split("\0")
            if path and not (ignore and ignored & set(path.split("/")[:-1]))
        ]

    def packages(self, files: list[str]) -> set[str]:
        names: set[str] = set()
        for path in files:
            if path.rpartition("/")[2] != "package.json" or path.count("/") > 2:
                continue
            try:
                data = json.loads(read(self.root / path))
            except ValueError:
                continue
            for key in ("dependencies", "devDependencies"):
                names |= set(data.get(key) or {})
        return names

    def has_text(self, pattern: str, globs: list[str], files: list[str]) -> bool:
        paths = [path for path in files if any(fnmatch.fnmatch(path, glob) for glob in globs)]
        if not paths:
            return False
        found = git(self.root, "grep", "--untracked", "-lE", "-e", pattern, "--", *globs)
        return bool(set(found.splitlines()) & set(paths))

    def detect(self) -> list[dict]:
        files = self.files()
        packages = self.packages(files)
        found = []
        for stack in self.stacks["stacks"]:
            globs = stack.get("files", [])
            wanted = stack.get("packages", [])
            if (
                any(fnmatch.fnmatch(name, want) for name in packages for want in wanted)
                or any(fnmatch.fnmatch(path, glob) for path in files for glob in globs)
                or any(
                    self.has_text(rule["pattern"], rule["files"], files)
                    for rule in stack.get("text", [])
                )
            ):
                found.append(stack)
        return found

    def missing_picks(self, found: list[dict]) -> dict[str, list[str]]:
        """Plugins a stack needs that the list neither turns on nor turns down."""
        missing: dict[str, list[str]] = {}
        for stack in found:
            names = [name for name in stack["needs"] if name not in self.settings]
            if names:
                missing[stack["name"]] = names
        return missing

    def unneeded(self, found: list[dict]) -> list[str]:
        """Plugins that are on for a stack this project no longer has."""
        used = {name for stack in found for name in stack["needs"] + stack.get("also", [])}
        belongs = {name for stack in self.stacks["stacks"] for name in stack["needs"]}
        return sorted((self.picked & belongs) - used)

    def skill_problems(self) -> tuple[list[str], list[str]]:
        """Return the listed skills that are missing and those that were edited by hand."""
        try:
            lock = json.loads(read(self.root / "skills-lock.json"))
            locked = lock["skills"]
        except (ValueError, KeyError):
            lock, locked = {}, {}
        try:
            exceptions = json.loads(read(self.root / SNAPSHOTS))["exceptions"]
        except (ValueError, KeyError):
            exceptions = {}
        missing, edited = [], []
        for name, entry in sorted(locked.items()):
            folder = self.root / ".agents/skills" / name
            if not (folder / "SKILL.md").is_file():
                missing.append(name)
                continue
            if lock.get("version", 1) > 1:
                # The skills tool leaves this hash empty when it couldn't verify the files.
                if entry.get("computedHash") != installed_hash(folder):
                    edited.append(name)
                continue
            # A few skills can't match the lock as installed, and that file records why.
            recorded = exceptions.get(name, {}).get("installedTreeHash")
            expected = recorded or entry.get("computedHash")
            if expected and expected != folder_hash(folder):
                edited.append(name)
        links = self.root / ".claude/skills"
        if links.is_dir():
            broken = {link.name for link in links.iterdir() if not link.exists()}
            missing = sorted(set(missing) | broken)
        return missing, edited


def collation(path: str) -> tuple:
    """Order paths the way the Skills CLI does, which is JavaScript's localeCompare."""
    order = "_-,;:!?.'\"()[]{}@*/\\&#%`^+<=>|~$"
    primary = []
    for char in path.lower():
        if char in order:
            primary.append((0, order.index(char)))
        elif char.isdigit():
            primary.append((1, ord(char)))
        else:
            primary.append((2, ord(char)))
    return tuple(primary), tuple(char.isupper() for char in path)


def installed_files(folder: Path, root: Path, prefix: str = "", above: tuple = ()) -> dict:
    """Every file the skills tool counts as part of a skill, by path."""
    real = folder.resolve()
    if real in above:
        return {}
    files = {}
    for path in folder.iterdir():
        target = path.resolve()
        if path.name == "metadata.json" or not path.exists():
            continue
        if path.is_symlink() and (
            (target != root and root not in target.parents)
            or ".git" in [part.lower() for part in target.relative_to(root).parts]
        ):
            continue
        if path.is_dir():
            if path.name not in (".git", "__pycache__", "__pypackages__"):
                files.update(installed_files(path, root, f"{prefix}{path.name}/", (*above, real)))
        elif path.is_file():
            files[prefix + path.name] = path.read_bytes()
    return files


def installed_hash(folder: Path) -> str:
    """Match computedHash in a version 2 lock. The skills tool's README describes the steps."""
    root = folder.resolve()
    while not (root / ".git").exists() and root != root.parent:
        root = root.parent
    if not (root / ".git").exists():
        root = folder.resolve()
    digest = hashlib.sha256()
    files = {name.encode(): content for name, content in installed_files(folder, root).items()}
    for name, content in sorted(files.items()):
        if b"\0" not in content:
            content = content.replace(b"\r\n", b"\n")
        digest.update(b"%s\0%d\0%s" % (name, len(content), content))
    return digest.hexdigest()


def folder_hash(folder: Path) -> str:
    """Match computedHash in a version 1 lock. See lockHash in check_skill_snapshots.mjs."""
    files = []
    for directory, folders, names in os.walk(folder):
        folders[:] = [name for name in folders if name not in (".git", "node_modules")]
        for name in names:
            path = Path(directory) / name
            if path.is_file() and not path.is_symlink():
                files.append(path)
    digest = hashlib.sha256()
    for path in sorted(files, key=lambda item: collation(item.relative_to(folder).as_posix())):
        digest.update(path.relative_to(folder).as_posix().encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


def is_owned(root: Path, owners: list[str]) -> bool:
    """Only this owner's repositories are checked. One with no remote yet is new work."""
    url = git(root, "remote", "get-url", "origin").strip()
    if not url:
        return True
    parts = re.split(r"[:/]", url)
    return len(parts) > 1 and parts[-2] in owners


def machine_problems(project: Project) -> list[str]:
    """Problems with this Mac's Codex setup that stop the project's list from working."""
    problems = []
    config = read(CODEX_HOME / "config.toml")
    trusted = set()
    folder = None
    for line in config.splitlines():
        header = PROJECT.match(line.strip())
        if header or line.startswith("["):
            folder = header.group(1) if header else None
        elif folder and re.match(r'trust_level\s*=\s*"trusted"', line.strip()):
            trusted.add(folder)
    common = git(project.root, "rev-parse", "--path-format=absolute", "--git-common-dir").strip()
    folders = {str(project.root.resolve()), str(Path(common).parent.resolve())}
    if not folders & trusted:
        problems.append(
            f"Codex ignores this project's list until {project.root} is trusted. "
            "Ask Patrick to trust it."
        )
    cache = CODEX_HOME / "plugins/cache"
    absent = [
        name
        for name in sorted(project.picked)
        if not any((cache / name.rpartition("@")[2] / name.rpartition("@")[0]).glob("*"))
    ]
    if absent:
        names = labels(project, absent)
        problems.append(f"Listed plugins aren't installed: {names}. Offer to install them.")
    personal = plugin_settings(config)
    managed = {name for path in MANAGED for name in read(ROOT / path).split() if "@" in name}
    forced = sorted(
        name
        for name, on in personal.items()
        if on and name not in project.picked and (name in managed or name.endswith(f"@{GROUPS}"))
    )
    if forced:
        problems.append(
            "Personal settings turn on plugins this project leaves off: "
            f"{labels(project, forced)}. Offer to run bootstrap in agent-tooling, which fixes that."
        )
    return problems


def stale_groups() -> str | None:
    """Skills that changed after Codex copied them into the installed groups."""
    folder = CODEX_HOME / "local" / GROUPS
    try:
        installed = (folder / "installed.json").stat().st_mtime
        script = json.loads(read(folder / "installed.json"))["script"]
    except (OSError, ValueError, KeyError):
        return None
    changed = []
    skipped = ("node_modules", "__pycache__", "evals")
    for link in sorted((folder / "sources").iterdir()):
        for directory, folders, names in os.walk(link.resolve()):
            folders[:] = [name for name in folders if name not in skipped]
            if any((Path(directory) / name).stat().st_mtime > installed for name in names):
                changed.append(link.name)
                break
    if not changed:
        return None
    return (
        f"Personal skills changed since they were installed: {', '.join(changed)}. "
        f"Offer to run `python3 {script} apply`."
    )


def labels(project: Project, names: list[str]) -> str:
    known = project.stacks["names"]
    return ", ".join(dict.fromkeys(known.get(name, name.rpartition("@")[0]) for name in names))


def advice(project: Project, found: list[dict]) -> list[str]:
    if project.settings.get("_default"):
        return []
    if not project.is_set_up:
        stacks = ", ".join(stack["name"] for stack in found) or "no known stack"
        return [
            f"This project has no skill and plugin list, so every plugin loads. It uses {stacks}. "
            f"Offer to set it up. `{COMMAND} show` lists the suggestions."
        ]
    return [
        f"This project uses {stack}, but its list doesn't mention {labels(project, names)}. "
        f"Offer to add it with `{COMMAND} write`, or to turn it down with --without so it isn't "
        "suggested again."
        for stack, names in project.missing_picks(found).items()
    ]


def open_project(folder: Path) -> Project | None:
    root = git(folder, "rev-parse", "--show-toplevel").strip()
    return Project(Path(root), json.loads(STACKS.read_text(encoding="utf-8"))) if root else None


def report(folder: Path, codex: bool = True) -> str | None:
    """What to tell a new chat, or None when nothing is wrong."""
    problems = []
    project = open_project(folder)
    if project and is_owned(project.root, project.stacks["owners"]):
        missing, edited = project.skill_problems()
        if missing:
            names = ", ".join(missing)
            problems.append(f"Listed skills are missing: {names}. Offer to restore them.")
        if edited:
            problems.append(
                f"Installed skills were edited by hand: {', '.join(edited)}. Ask whether to undo "
                "the edit, or keep it and drop the skill from skills-lock.json so updates leave "
                "it alone."
            )
        problems += advice(project, project.detect())
        if codex and project.is_set_up:
            problems += machine_problems(project)
    if codex:
        stale = stale_groups()
        problems += [stale] if stale else []
    if not problems:
        return None
    return (
        "Project skills check. Tell Patrick about these in your first reply, in a sentence or two, "
        "and wait for his yes before you change anything. Restored skills load in a new chat.\n- "
        + "\n- ".join(problems)
    )


def files_at(project: Project, commit: str | None) -> dict[str, str]:
    """The files that decide how long the skill list is, from a commit or the working tree."""
    wanted = re.compile(r"^\.agents/skills/.*/(SKILL\.md|agents/openai\.yaml)$")
    if commit is None:
        paths = [path for path in project.files(ignore=False) if wanted.match(path)]
        return {path: read(project.root / path) for path in [CONFIG, *paths]}
    listed = git(project.root, "ls-tree", "-r", "-z", "--name-only", commit, ".agents/skills")
    paths = [path for path in listed.split("\0") if wanted.match(path)]
    return {path: git(project.root, "show", f"{commit}:{path}") for path in [CONFIG, *paths]}


def list_sizes(project: Project, commit: str | None = None) -> dict[str, int]:
    """What fills this project's skill list, or nothing when it keeps no list."""
    files = files_at(project, commit)
    settings = plugin_settings(files.pop(CONFIG))
    if settings.get("_default") is not False:
        return {}
    picked = {name for name, on in settings.items() if on}
    return skill_sizes.project_sizes(picked, files)


def size_summary(project: Project, sizes: dict[str, int]) -> str:
    largest = sorted(sizes.items(), key=lambda item: -item[1])[:5]
    parts = (f"{project.stacks['names'].get(name, name)} {size:,}" for name, size in largest)
    return f"Skill list: about {sum(sizes.values()):,} characters. Largest: {', '.join(parts)}."


def check_size(project: Project, base: str | None) -> tuple[bool, str]:
    """Fail only when a change makes a list that is over its limit longer."""
    sizes = list_sizes(project)
    if not sizes:
        return True, ""
    total, limit = sum(sizes.values()), skill_sizes.limit(read(project.root / CONFIG))
    summary = size_summary(project, sizes)
    unknown = sorted(project.picked - set(sizes))
    if unknown:
        summary += f" It leaves out {', '.join(unknown)}, which has no saved size."
    if total <= limit:
        return True, summary
    if base is None:
        return True, f"{summary} That's over the limit of {limit:,}, so Codex shortens some."
    if not git(project.root, "rev-parse", "--verify", f"{base}^{{commit}}"):
        return False, f"{summary} That's over the limit, and {base} isn't here to compare with."
    before = sum(list_sizes(project, base).values())
    if before and total <= before:
        return True, f"{summary} That's over the limit of {limit:,}, but this change adds nothing."
    return False, (
        f"{summary} This change takes it from {before:,} to {total:,}, over the limit of "
        f"{limit:,}, so Codex would shorten more descriptions. Turn something off, or raise the "
        f"limit by adding a line to {CONFIG}: # skill-list-limit = {total + 500 - total % 500} "
        "and your reason"
    )


def check(project: Project, base: str | None = None) -> int:
    missing, edited = project.skill_problems()
    level = {True: "::error::", False: "ERROR "}[bool(os.environ.get("GITHUB_ACTIONS"))]
    note = level.replace("error", "warning").replace("ERROR", "NOTE")
    for name in missing:
        print(f"{level}{name} is listed for this project but isn't in .agents/skills")
    for name in edited:
        print(f"{note}{name} was edited by hand and no longer matches skills-lock.json")
    for line in advice(project, project.detect()):
        print(f"{note}{line}")
    if not missing:
        print("Every listed skill is present.")
    fits, size = check_size(project, base)
    if size:
        print(size if fits else f"{level}{size}")
    return 1 if missing or not fits else 0


def show(project: Project) -> int:
    found = project.detect()
    print("Stacks:", ", ".join(stack["name"] for stack in found) or "none found")
    if not project.is_set_up:
        print("No list yet. Setup would turn on:")
        print("  Every project:", labels(project, project.stacks["everyProject"]))
        for stack in found:
            print(f"  {stack['name']}:", labels(project, stack["needs"] + stack.get("also", [])))
        return 0
    print("On:", labels(project, sorted(project.picked)) or "nothing")
    declined = sorted(
        name for name, on in project.settings.items() if not on and name != "_default"
    )
    print("Turned down:", labels(project, declined) or "nothing")
    for stack, names in project.missing_picks(found).items():
        print(f"To add for {stack}:", labels(project, names))
    if project.unneeded(found):
        print("No longer needed:", labels(project, project.unneeded(found)))
    print(check_size(project, None)[1])
    return 0


def table(name: str, on: bool, label: str | None) -> str:
    comment = f"# {label}\n" if label else ""
    return f'{comment}[plugins."{name}"]\nenabled = {str(on).lower()}\n'


def full_names(stacks: dict, given: list[str]) -> list[str]:
    """Accept "firebase" or "Mobbin" as well as the full plugin name."""
    known = {name for stack in stacks["stacks"] for name in stack["needs"] + stack.get("also", [])}
    known |= set(stacks["everyProject"]) | set(stacks["names"]) | set(stacks["extras"])
    names = []
    for item in given:
        short = {name for name in known if item in (name, name.rpartition("@")[0])}
        short |= {name for name, label in stacks["names"].items() if label.lower() == item.lower()}
        if not short:
            raise ValueError(f"{item} isn't in {STACKS.name}")
        names += sorted(short)
    return names


def write(project: Project, extra: list[str], declined: list[str], everything: bool) -> int:
    stacks = project.stacks
    extra, declined = full_names(stacks, extra), full_names(stacks, declined)
    wanted = dict.fromkeys(extra)
    if not project.is_set_up:
        for stack in project.detect():
            wanted.update(dict.fromkeys(stack["needs"] + stack.get("also", [])))
        wanted = {} if everything else {**dict.fromkeys(stacks["everyProject"]), **wanted}
        # A choice someone already wrote down stands, unless --with or --without names it.
        wanted = {name: None for name in wanted if name in extra or name not in project.settings}
    else:
        for names in project.missing_picks(project.detect()).values():
            wanted.update(dict.fromkeys(names))
    choices = {name: name not in declined for name in [*wanted, *declined]}

    path = project.root / CONFIG
    text = read(path)
    added = []
    for name, on in choices.items():
        updated = set_plugin(text, name, on)
        if updated is None:
            added.append(name)
        else:
            text = updated
    blocks = []
    if everything or not project.is_set_up:
        about = (
            "# Load every plugin here. This project's owner chose not to keep a list.\n"
            if everything
            else "# Load only the plugins this project uses. Connections such as Linear and GitHub "
            "stay available.\n"
        )
        updated = set_plugin(text, "_default", everything)
        if updated is None:
            blocks.append(f"{about}[plugins._default]\nenabled = {str(everything).lower()}\n")
        else:
            text = updated
    local = [name for name in added if name.endswith(f"@{GROUPS}")]
    shared = [name for name in added if name not in local]
    blocks += [table(name, choices[name], stacks["names"].get(name)) for name in shared]
    if local:
        about = "# Local skill groups. A machine without them ignores these.\n"
        note = "" if GROUPS in text else about
        blocks.append(note + "\n".join(table(name, choices[name], None) for name in local))
    path.parent.mkdir(exist_ok=True)
    parts = ([text.rstrip() + "\n"] if text.strip() else []) + blocks
    path.write_text("\n".join(parts), encoding="utf-8")
    return show(Project(project.root, stacks))


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("command", choices=["show", "write", "check"])
    parser.add_argument("folder", type=Path, nargs="?", default=Path.cwd())
    parser.add_argument("--with", dest="extra", action="append", default=[], metavar="PLUGIN")
    parser.add_argument("--without", action="append", default=[], metavar="PLUGIN")
    parser.add_argument(
        "--everything", action="store_true", help="Keep no list and load every plugin."
    )
    parser.add_argument("--base", metavar="COMMIT", help="Compare the list's size with this.")
    arguments = parser.parse_args()
    project = open_project(arguments.folder)
    if project is None:
        print(f"Not a Git repository: {arguments.folder}", file=sys.stderr)
        return 2
    if arguments.command == "write":
        try:
            return write(project, arguments.extra, arguments.without, arguments.everything)
        except ValueError as error:
            print(error, file=sys.stderr)
            return 2
    if arguments.command == "check":
        return check(project, arguments.base)
    return show(project)


if __name__ == "__main__":
    sys.exit(main())
