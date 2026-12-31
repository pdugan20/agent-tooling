"""Cover what the device check updates, leaves alone and reports."""

import fcntl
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
        wait = "WAIT_FOR_OTHER_CHAT = 10"
        hook = HOOK.read_text()
        self.assertIn(wait, hook)
        hook = hook.replace(wait, "WAIT_FOR_OTHER_CHAT = 0.2")
        self.tooling_source, self.tooling = self.repository(
            "tooling", {"global/hooks/check.py": hook, "global/AGENTS.md": "old"}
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

    def state(self, **changes):
        """Read the saved state, after changing it when asked."""
        saved = self.local / "device-update.json"
        state = json.loads(saved.read_text()) if saved.exists() else {}
        if changes:
            state.update(changes)
            saved.write_text(json.dumps(state))
        return state

    def check(self, again=True, cwd=None):
        """Start a chat. By default, as if the last check and update were a while ago."""
        if again and self.state():
            self.state(checked=0, rules=0)
        result = subprocess.run(
            [sys.executable, str(self.tooling / "global/hooks/check.py")],
            env=self.env,
            cwd=cwd,
            capture_output=True,
            text=True,
        )
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        if not result.stdout:
            return ""
        return json.loads(result.stdout)["hookSpecificOutput"]["additionalContext"]

    def away(self, *sources):
        for source in sources:
            source.rename(source.with_name(source.name + "-away"))

    def test_says_nothing_when_everything_is_current(self):
        self.assertEqual(self.check(), "")

    def test_updates_every_checkout_and_asks_for_the_new_rules_to_be_read(self):
        self.commit(self.tooling_source, {"global/AGENTS.md": "new"})
        self.commit(self.notes_source, {"note.md": "new"})
        self.assertIn(f"Read {self.codex}/AGENTS.md again", self.check())
        self.assertEqual((self.tooling / "global/AGENTS.md").read_text(), "new")
        self.assertEqual((self.notes / "note.md").read_text(), "new")
        # A chat that started at the same moment may have read the old rules too.
        self.assertIn(f"Read {self.codex}/AGENTS.md again", self.check(again=False))
        self.assertEqual(self.check(), "")

    def test_a_change_outside_the_rules_updates_without_a_message(self):
        self.commit(self.tooling_source, {"docs.md": "new"})
        self.assertEqual(self.check(), "")
        self.assertTrue((self.tooling / "docs.md").exists())

    def test_leaves_a_checkout_with_work_alone_and_says_it_is_behind(self):
        cases = {
            "has edits or new files": [
                lambda repo: (repo / "note.md").write_text("mine"),
                lambda repo: (repo / "draft.md").write_text("mine"),
            ],
            "has commits of its own": [lambda repo: self.commit(repo, {"note.md": "mine"})],
            "not on trunk": [lambda repo: self.git(repo, "checkout", "--quiet", "-b", "mine")],
        }
        for number, (reason, change) in enumerate(
            (reason, change) for reason, changes in cases.items() for change in changes
        ):
            with self.subTest(reason, case=number):
                source, checkout = self.repository(f"case-{number}", {"note.md": "old"})
                (self.local / "device-checkouts.txt").write_text(str(checkout))
                self.commit(source, {"other.md": "new"})
                change(checkout)
                before = self.git(checkout, "rev-parse", "HEAD")
                self.assertIn(f"{checkout} is behind and {reason}", self.check())
                self.assertEqual(self.git(checkout, "rev-parse", "HEAD"), before)

    def test_keeps_an_ignored_file_that_an_update_would_replace(self):
        self.commit(self.notes_source, {".gitignore": "secret.txt\n"})
        self.check()
        (self.notes / "secret.txt").write_text("mine")
        (self.notes_source / "secret.txt").write_text("theirs")
        self.git(self.notes_source, "add", "--force", "secret.txt")
        self.git(self.notes_source, "commit", "--quiet", "--message", "track it")
        self.assertIn("couldn't be moved forward by Git", self.check())
        self.assertEqual((self.notes / "secret.txt").read_text(), "mine")

    def test_edits_are_fine_when_nothing_is_new(self):
        (self.notes / "note.md").write_text("mine")
        self.assertEqual(self.check(), "")

    def test_follows_a_renamed_default_branch(self):
        self.git(self.notes_source, "branch", "--move", "main")
        self.commit(self.notes_source, {"note.md": "new"})
        self.assertIn("not on main", self.check())

    def test_ignores_a_path_that_depends_on_where_the_chat_started(self):
        source, checkout = self.repository("elsewhere", {"note.md": "old"})
        self.commit(source, {"note.md": "new"})
        (self.local / "device-checkouts.txt").write_text(f".\n{self.tooling}\n")
        self.assertEqual(self.check(cwd=checkout), "")
        self.assertEqual((checkout / "note.md").read_text(), "old")

    def test_says_a_listed_checkout_is_missing(self):
        (self.local / "device-checkouts.txt").write_text(str(self.base / "gone"))
        self.assertIn("gone isn't on this Mac", self.check())

    def test_offline_is_quiet_until_it_lasts_a_day(self):
        self.away(self.tooling_source, self.notes_source)
        self.assertEqual(self.check(), "")
        self.state(offline=time.time() - 2 * 24 * 60 * 60)
        self.assertIn("hasn't been able to check", self.check())

    def test_names_the_one_checkout_it_cannot_reach(self):
        self.away(self.notes_source)
        self.assertIn(f"{self.notes} couldn't be checked", self.check())

    def test_repeats_what_is_wrong_to_the_next_chat_without_checking_again(self):
        self.commit(self.notes_source, {"note.md": "new"})
        (self.notes / "note.md").write_text("mine")
        first = self.check()
        self.git(self.notes, "checkout", "--quiet", "note.md")
        self.assertEqual(self.check(again=False), first)
        self.assertEqual(self.check(), "")

    def test_recovers_from_a_damaged_state_file(self):
        recent = json.dumps({"checked": time.time() + 60})
        for text in ("{", "[]", '{"checked": "soon"}', recent):
            with self.subTest(text):
                (self.local / "device-update.json").write_text(text)
                self.assertEqual(self.check(again=False), "")
                self.assertEqual(self.state()["messages"], [])

    def test_one_failed_check_does_not_hide_the_others(self):
        self.commit(self.tooling_source, {"global/AGENTS.md": "new"})
        (self.local / "skill-groups").mkdir()
        (self.local / "skill-groups/installed.json").write_text("{")
        message = self.check()
        self.assertIn(f"Read {self.codex}/AGENTS.md again", message)
        self.assertIn("The check of skills on this Mac failed", message)

    def test_a_chat_that_cannot_wait_is_told_to_read_the_rules_once_they_are_updated(self):
        with (self.local / "device-update.lock").open("w") as handle:
            fcntl.flock(handle, fcntl.LOCK_EX)
            self.assertIn("Wait 30 seconds, then read", self.check())

    def test_says_when_setup_has_to_run_again(self):
        head = self.git(self.tooling, "rev-parse", "HEAD")
        (self.local / "device-setup").write_text(f"{head}\n{sys.executable}\n")
        self.assertEqual(self.check(), "")
        self.commit(self.tooling_source, {"scripts/link_xcode_skills.py": ""})
        self.assertIn("npm run bootstrap", self.check())

    def test_a_damaged_setup_record_asks_for_setup_again(self):
        (self.local / "device-setup").write_text("")
        self.assertIn("npm run bootstrap", self.check())

    def test_reports_what_it_found_when_the_result_cannot_be_saved(self):
        (self.local / "device-checkouts.txt").write_text(str(self.base / "gone"))
        (self.local / "device-update.json.part").mkdir()
        message = self.check()
        self.assertIn("gone isn't on this Mac", message)
        self.assertIn("couldn't save its result", message)

    def skill_groups(self, output, code=1):
        """Stand in for the private script that installs skill groups."""
        script = self.base / "groups.py"
        script.write_text(f"import sys\nprint({output!r}, end='')\nsys.exit({code})\n")
        groups = self.local / "skill-groups"
        groups.mkdir(exist_ok=True)
        (groups / "installed.json").write_text(json.dumps({"script": str(script)}))

    def test_names_old_skills_and_where_to_read_them(self):
        self.skill_groups("Out of date: review\nOut of date: ship\n")
        message = self.check()
        self.assertIn("skill groups are old: review, ship. Read a skill in them at", message)
        self.assertNotIn("needs attention", message)

    def test_reports_any_other_problem_with_the_skills(self):
        for output in ("", "Link is back: /x\n", "Out of date: the list for chats\n"):
            with self.subTest(output):
                self.skill_groups(output)
                self.assertIn("skill setup on this Mac needs attention", self.check())

    def test_current_skills_are_quiet(self):
        self.skill_groups("Skill groups are up to date.\n", code=0)
        self.assertEqual(self.check(), "")

    def test_runs_the_private_script_with_the_recorded_python(self):
        self.skill_groups("", code=0)
        python = self.base / "python"
        python.write_text("#!/bin/sh\necho 'Out of date: review'\nexit 1\n")
        python.chmod(0o755)
        (self.local / "device-setup").write_text(f"\n{python}\n")
        self.assertIn("old: review", self.check())


if __name__ == "__main__":
    unittest.main()
