"""Cover what the device check updates, leaves alone and reports."""

import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

HOOK = Path(__file__).resolve().parents[1] / "global/hooks/device_update_check.py"


class DeviceUpdateTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name).resolve()
        self.codex = self.base / "codex"
        self.local = self.codex / "local"
        self.local.mkdir(parents=True)
        self.env = {
            "PATH": os.environ["PATH"],
            "HOME": str(self.base),
            "CODEX_HOME": str(self.codex),
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_AUTHOR_NAME": "Test",
            "GIT_AUTHOR_EMAIL": "test@example.com",
            "GIT_COMMITTER_NAME": "Test",
            "GIT_COMMITTER_EMAIL": "test@example.com",
        }
        self.tooling_source, self.tooling = self.repository(
            "tooling", {"global/hooks/check.py": HOOK.read_text(), "global/AGENTS.md": "old"}
        )
        self.notes_source, self.notes = self.repository("notes", {"note.md": "old"})
        (self.local / "device-checkouts.txt").write_text(f"# Private.\n{self.notes}\n")

    def git(self, folder, *arguments):
        return subprocess.run(
            ["git", *arguments],
            cwd=folder,
            env=self.env,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()

    def commit(self, repo, files):
        for name, text in files.items():
            (repo / name).parent.mkdir(parents=True, exist_ok=True)
            (repo / name).write_text(text)
        self.git(repo, "add", "--all")
        self.git(repo, "commit", "--quiet", "--message", "change")

    def repository(self, name, files):
        source = self.base / f"{name}-source"
        self.git(self.base, "init", "--quiet", "--initial-branch=trunk", str(source))
        self.commit(source, files)
        checkout = self.base / name
        self.git(self.base, "clone", "--quiet", str(source), str(checkout))
        return source, checkout

    def check(self, again=True):
        """Start a chat. By default, forget that the last one just checked."""
        saved = self.local / "device-update.json"
        if again and saved.exists():
            saved.write_text(json.dumps({**json.loads(saved.read_text()), "checked": 0}))
        result = subprocess.run(
            [sys.executable, str(self.tooling / "global/hooks/check.py")],
            input=json.dumps({"session_id": "this-chat"}),
            env=self.env,
            capture_output=True,
            text=True,
        )
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        if not result.stdout:
            return ""
        return json.loads(result.stdout)["hookSpecificOutput"]["additionalContext"]

    def test_says_nothing_when_everything_is_current(self):
        self.assertEqual(self.check(), "")

    def test_updates_every_checkout_and_asks_for_the_new_rules_to_be_read(self):
        self.commit(self.tooling_source, {"global/AGENTS.md": "new"})
        self.commit(self.notes_source, {"note.md": "new"})
        self.assertIn(f"Read {self.codex}/AGENTS.md again", self.check())
        self.assertEqual((self.tooling / "global/AGENTS.md").read_text(), "new")
        self.assertEqual((self.notes / "note.md").read_text(), "new")
        self.assertEqual(self.check(again=False), "")

    def test_a_change_outside_the_rules_updates_without_a_message(self):
        self.commit(self.tooling_source, {"docs.md": "new"})
        self.assertEqual(self.check(), "")
        self.assertTrue((self.tooling / "docs.md").exists())

    def test_leaves_a_checkout_with_work_alone_and_says_it_is_behind(self):
        self.commit(self.notes_source, {"other.md": "new"})
        cases = {
            "has edits": lambda: (self.notes / "note.md").write_text("mine"),
            "has commits of its own": lambda: self.commit(self.notes, {"note.md": "mine"}),
            "not on trunk": lambda: self.git(self.notes, "checkout", "--quiet", "-b", "mine"),
        }
        for reason, change in cases.items():
            with self.subTest(reason):
                change()
                message = self.check()
                self.assertIn(f"{self.notes} is 1 commits behind and {reason}", message)
                self.assertEqual((self.notes / "note.md").read_text(), "mine")
                self.assertFalse((self.notes / "other.md").exists())

    def test_edits_are_fine_when_nothing_is_new(self):
        (self.notes / "note.md").write_text("mine")
        self.assertEqual(self.check(), "")

    def test_says_a_listed_checkout_is_missing(self):
        (self.local / "device-checkouts.txt").write_text(str(self.base / "gone"))
        self.assertIn("gone isn't on this Mac", self.check())

    def test_offline_is_quiet_until_it_lasts_a_day(self):
        self.check()
        for source in (self.tooling_source, self.notes_source):
            source.rename(source.with_name(source.name + "-away"))
        self.assertEqual(self.check(), "")
        saved = self.local / "device-update.json"
        state = json.loads(saved.read_text())
        saved.write_text(json.dumps({**state, "reached": time.time() - 2 * 24 * 60 * 60}))
        self.assertIn("hasn't been able to check", self.check())

    def test_names_the_one_checkout_it_cannot_reach(self):
        self.notes_source.rename(self.base / "away")
        self.assertIn(f"{self.notes} couldn't be checked", self.check())

    def test_repeats_what_is_wrong_to_the_next_chat_without_checking_again(self):
        self.commit(self.notes_source, {"note.md": "new"})
        (self.notes / "note.md").write_text("mine")
        first = self.check()
        self.commit(self.notes_source, {"note.md": "newer"})
        self.assertEqual(self.check(again=False), first)

    def test_says_when_setup_has_to_run_again(self):
        (self.local / "device-setup").write_text(self.git(self.tooling, "rev-parse", "HEAD"))
        self.assertEqual(self.check(), "")
        self.commit(self.tooling_source, {"config/new.json": "{}"})
        self.assertIn("npm run bootstrap", self.check())

    def skill_groups(self, output, code=1):
        """Stand in for the private script that installs skill groups."""
        script = self.base / "groups.py"
        script.write_text(
            "import pathlib, sys\n"
            "if sys.argv[1] == 'refresh':\n"
            f"    pathlib.Path({str(self.base / 'refreshed')!r}).touch()\n"
            "else:\n"
            f"    print({output!r}, end='')\n"
            f"    sys.exit({code})\n"
        )
        groups = self.local / "skill-groups"
        groups.mkdir(exist_ok=True)
        (groups / "installed.json").write_text(json.dumps({"script": str(script)}))

    def session(self, name, age):
        folder = self.codex / "sessions/2026/01/02"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"rollout-{name}.jsonl"
        path.touch()
        os.utime(path, (time.time() - age,) * 2)

    def test_replaces_old_skills_when_no_other_chat_is_active(self):
        self.skill_groups("Out of date: review\nOut of date: the list for chats\n")
        self.session("this-chat", 0)
        self.session("other", 60 * 60)
        self.assertIn("are being replaced: review. For this chat", self.check())
        for _ in range(50):
            if (self.base / "refreshed").exists():
                break
            time.sleep(0.1)
        self.assertTrue((self.base / "refreshed").exists())

    def test_leaves_old_skills_while_another_chat_is_active(self):
        self.skill_groups("Out of date: review\n")
        self.session("other", 60)
        message = self.check()
        self.assertIn("skill groups are old: review. Read a skill", message)
        time.sleep(0.3)
        self.assertFalse((self.base / "refreshed").exists())

    def test_current_skills_are_quiet_and_a_broken_check_is_not(self):
        self.skill_groups("Skill groups are up to date.\n", code=0)
        self.assertEqual(self.check(), "")
        self.skill_groups("")
        self.assertIn("couldn't be checked", self.check())


if __name__ == "__main__":
    unittest.main()
