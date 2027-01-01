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
LINK = re.compile(r"\[[^\]]*\]\(<?([^)>\s]+)>?\)")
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
    for link in LINK.findall(CODE.sub("", text)):
        if re.match(r"[a-z][a-z0-9+.-]*:", link) or link.startswith("/"):
            continue
        name, _, anchor = link.partition("#")
        target = (path.parent / name) if name else path
        if not target.exists():
            found.append(f"{link} doesn't exist")
        elif (
            anchor
            and target.suffix == ".md"
            and anchor not in anchors(target.read_text(encoding="utf-8"))
        ):
            found.append(f"{link} has no heading with that name")
    for code in CODE.findall(text):
        name = code.strip().split(" ")[0].split("#")[0]
        example = re.search(r"[*<>{}$…]|[A-Z]{4}", name)
        if name.startswith(FOLDERS) and not example and not (root / name).exists():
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
        good = f"[a]({here.name}) [b](https://x.test/y) [c](#a-title)\n\n# A title\n"
        self.assertEqual(
            problems(here, "```\n[x](gone.md)\n```\n" + good.replace(" [c](#a-title)", ""), ROOT),
            [],
        )
        gone = FOLDERS[0] + "gone.sh"
        text = f"[x](gone.md) and `{gone} --now` and `{FOLDERS[0]}NAME.sh`"
        self.assertEqual(len(problems(here, text, ROOT)), 2)
        self.assertIn("a-title", anchors(good))


if __name__ == "__main__":
    unittest.main()
