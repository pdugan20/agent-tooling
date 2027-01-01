"""Links and file paths in the docs still lead somewhere."""

import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Copies of other people's files stay as they came, and a changelog describes the past.
SKIP = ("CHANGELOG", ".agents/", ".claude/")
# Folders only this repository has, so a path that starts with one can't mean another repository.
FOLDERS = ("global/", "scripts/")
FENCE = re.compile(r"^ *(```+|~~~+).*?^ *\1[^\n]*$", re.M | re.S)
LINK = re.compile(
    r"\[[^\]]*\]\(<?([^)>\s]+)>?(?: +[\"'(][^)]*)?\)|^ *\[[^\]^]+\]: *<?([^>\s]+)>?", re.M
)
# Words the docs use where a real name goes.
EXAMPLE = re.compile(r"[*<>{}$…]|(?:^|[/.-])(?:NAME|FOLDER|PATH|FILE|ID|TIME)(?:[/.-]|$)")
CODE = re.compile(r"`([^`\n]+)`")


def anchors(text: str) -> set[str]:
    """Return the link targets GitHub makes from headings."""
    found: dict[str, int] = {}
    names = set()
    for heading in re.findall(r"^#+ +(.+?) *#*$", FENCE.sub("", text), re.M):
        plain = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading)
        name = re.sub(r"[^\w\- ]", "", plain.lower()).replace(" ", "-")
        count = found.get(name, 0)
        found[name] = count + 1
        names.add(f"{name}-{count}" if count else name)
    return names


def problems(path: Path, text: str, root: Path) -> list[str]:
    """Return every relative link and file path in a doc that leads nowhere."""
    text = FENCE.sub("", text)
    found = []
    for inline, reference in LINK.findall(CODE.sub("", text)):
        link = inline or reference
        if re.match(r"[a-z][a-z0-9+.-]*:|//|/Users/", link):
            continue
        name, _, anchor = link.partition("#")
        # GitHub reads a leading slash as the top of the repository.
        base = root if name.startswith("/") else path.parent
        target = base / name.lstrip("/") if name else path
        if target != path and not target.exists():
            found.append(f"{link} doesn't exist")
        elif (
            anchor
            and target.suffix == ".md"
            and anchor
            not in anchors(text if target == path else target.read_text(encoding="utf-8"))
        ):
            found.append(f"{link} has no heading with that name")
    for code in CODE.findall(text):
        for word in code.split():
            name = word.split("#")[0].rstrip(".,:;)")
            if name.startswith(FOLDERS) and not EXAMPLE.search(name) and not (root / name).exists():
                found.append(f"{name} doesn't exist")
    return found


class DocLinksTest(unittest.TestCase):
    def test_docs_lead_somewhere(self) -> None:
        names = subprocess.run(
            ["git", "-C", str(ROOT), "ls-files", "-z", "--", "*.md"],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.split("\0")
        for name in names:
            if name and not name.startswith(SKIP) and (ROOT / name).is_file():
                with self.subTest(name):
                    path = ROOT / name
                    text = path.read_text(encoding="utf-8")
                    self.assertEqual(problems(path, text, ROOT), [])

    def test_finds_what_moved(self) -> None:
        here = Path(__file__)
        first = FOLDERS[0]
        for text in (
            "[x](gone.md)",
            '[x](gone.md "A title")',
            "[x][y]\n\n[y]: gone.md",
            "[x](/gone.md)",
            "[x](#gone)",
            f"`{first}gone.sh`",
            f"`bash {first}gone.sh --now`",
            f"`{first}GONE.md`",
        ):
            with self.subTest(text):
                self.assertEqual(len(problems(here.with_suffix(".md"), text, ROOT)), 1)

    def test_leaves_the_rest_alone(self) -> None:
        here = Path(__file__)
        for text in (
            f"[a]({here.name}) [b](https://x.test/y) [c](mailto:a@x.test)",
            "```\n[x](gone.md)\n```",
            f"`{FOLDERS[0]}NAME.sh` and `{FOLDERS[0]}*.md`",
            "`elsewhere/gone.sh`",
        ):
            with self.subTest(text):
                self.assertEqual(problems(here, text, ROOT), [])
        self.assertEqual(anchors("# A title\n## A title\n"), {"a-title", "a-title-1"})


if __name__ == "__main__":
    unittest.main()
