"""Cover each case in which a project's skills or plugins can be missing or wrong."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import project_skills

ROOT = Path(__file__).resolve().parents[1]
HOOK = ROOT / "global/hooks/project_skills_check.py"


class ProjectSkillsTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name).resolve()
        self.repo = self.base / "app"
        self.repo.mkdir()
        self.git("init", "-q")
        self.git("remote", "add", "origin", "git@github.com:pdugan20/app.git")
        self.codex = self.base / "codex"
        self.codex.mkdir()
        self.config = self.codex / "config.toml"
        self.config.write_text(f'[projects."{self.repo}"]\ntrust_level = "trusted"\n')
        patch = mock.patch.object(project_skills, "CODEX_HOME", self.codex)
        patch.start()
        self.addCleanup(patch.stop)

    def git(self, *arguments: str) -> None:
        subprocess.run(["git", "-C", str(self.repo), *arguments], check=True)

    def packages(self, *names: str) -> None:
        data = {"dependencies": dict.fromkeys(names, "1.0.0")}
        (self.repo / "package.json").write_text(json.dumps(data))

    def project(self) -> project_skills.Project:
        project = project_skills.open_project(self.repo)
        assert project
        return project

    def write(self, extra=(), without=(), everything=False) -> None:
        with mock.patch("builtins.print"):
            project_skills.write(self.project(), list(extra), list(without), everything)

    def install(self) -> None:
        for name in self.project().picked:
            plugin, _, market = name.rpartition("@")
            (self.codex / "plugins/cache" / market / plugin / "1.0.0").mkdir(parents=True)

    def lock_skill(self, name: str = "hig") -> Path:
        folder = self.repo / ".agents/skills" / name
        folder.mkdir(parents=True)
        (folder / "SKILL.md").write_text("Guidance")
        entry = {"computedHash": project_skills.folder_hash(folder)}
        (self.repo / "skills-lock.json").write_text(json.dumps({"skills": {name: entry}}))
        return folder / "SKILL.md"

    def report(self, **options) -> str:
        return project_skills.report(self.repo, **options) or ""

    def ready(self, *packages: str) -> None:
        self.packages(*packages)
        self.write()
        self.install()

    def test_nothing_to_say_when_the_project_is_set_up(self):
        self.ready("firebase")
        self.lock_skill()
        self.assertEqual(self.report(), "")

    def test_setup_was_skipped(self):
        self.packages("next", "firebase")
        text = self.report()
        self.assertIn("no skill and plugin list", text)
        self.assertIn("It uses Next.js, Firebase.", text)

    def test_a_stack_added_later_is_suggested_until_answered(self):
        self.ready("next")
        self.packages("next", "firebase")
        self.assertIn("uses Firebase, but its list doesn't mention firebase", self.report())
        self.write(without=["firebase"])
        self.assertEqual(self.report(), "")
        self.assertIs(self.project().settings["firebase@firebase"], False)
        self.write(extra=["firebase"])
        self.assertIn("firebase@firebase", self.project().picked)

    def test_write_accepts_the_suggestions_and_keeps_other_settings(self):
        (self.repo / ".codex").mkdir()
        config = self.repo / ".codex/config.toml"
        config.write_text("[mcp_servers.mobilebuildmcp]\nenabled = true\n")
        self.ready("next")
        self.packages("next", "@supabase/ssr")
        self.write()
        self.assertIn("supabase@openai-curated-remote", self.project().picked)
        text = config.read_text()
        self.assertTrue(text.startswith("[mcp_servers.mobilebuildmcp]\nenabled = true\n"))
        self.assertEqual(text.count("[plugins._default]"), 1)
        self.assertNotIn("mobilebuildmcp", self.project().settings)
        again = text
        self.write()
        self.assertEqual(config.read_text(), again)

    def test_any_valid_spelling_of_a_choice_is_updated(self):
        (self.repo / ".codex").mkdir()
        config = self.repo / ".codex/config.toml"
        config.write_text(
            "[plugins._default]\nenabled=false\n"
            '[plugins."firebase@firebase"] # why\n# kept\n  enabled=true # on\n'
            '[plugins."figma@openai-curated-remote"]\n[other]\nenabled = true\n'
        )
        self.write(extra=["figma"], without=["firebase"])
        settings = self.project().settings
        self.assertIs(settings["firebase@firebase"], False)
        self.assertIs(settings["figma@openai-curated-remote"], True)
        text = config.read_text()
        self.assertIn("  enabled=false # on\n", text)
        self.assertIn("[other]\nenabled = true\n", text)
        self.assertEqual(text.count("figma@"), 1)

    def test_first_setup_keeps_choices_that_were_already_made(self):
        self.packages("firebase")
        (self.repo / ".codex").mkdir()
        config = self.repo / ".codex/config.toml"
        config.write_text('[plugins._default]\n\n[plugins."firebase@firebase"]\nenabled = false\n')
        self.write()
        settings = self.project().settings
        self.assertIs(settings["_default"], False)
        self.assertIs(settings["firebase@firebase"], False)
        self.assertEqual(config.read_text().count("[plugins._default]"), 1)
        self.write(extra=["firebase"])
        self.assertIs(self.project().settings["firebase@firebase"], True)

    def test_an_unknown_plugin_is_refused(self):
        with self.assertRaises(ValueError):
            self.write(extra=["firebsae"])
        self.assertFalse((self.repo / ".codex").exists())

    def test_an_owner_can_choose_to_keep_no_list(self):
        self.packages("firebase")
        self.write(everything=True)
        self.assertEqual(self.report(), "")

    def test_a_project_with_a_list_can_drop_it(self):
        self.ready("next")
        self.write(everything=True)
        self.packages("next", "firebase")
        self.assertIs(self.project().settings["_default"], True)
        self.assertEqual(self.report(), "")

    def test_a_listed_skill_is_missing(self):
        self.ready("next")
        self.lock_skill().unlink()
        self.assertIn("Listed skills are missing: hig", self.report())
        self.assertIn("Listed skills are missing: hig", self.report(codex=False))
        with mock.patch("builtins.print") as printed:
            self.assertEqual(project_skills.check(self.project()), 1)
        self.assertIn("hig is listed", printed.call_args_list[0].args[0])

    def test_a_claude_link_points_at_nothing(self):
        self.ready("next")
        (self.repo / ".claude/skills").mkdir(parents=True)
        (self.repo / ".claude/skills/gone").symlink_to("../../.agents/skills/gone")
        self.assertIn("Listed skills are missing: gone", self.report())

    def test_an_installed_skill_was_edited(self):
        self.ready("next")
        self.lock_skill().write_text("My version")
        self.assertIn("edited by hand: hig", self.report())
        with mock.patch("builtins.print"):
            self.assertEqual(project_skills.check(self.project()), 0)

    def test_the_new_lock_format_is_read(self):
        self.ready("next")
        skill = self.lock_skill()
        path = self.repo / "skills-lock.json"

        def lock(value: str) -> None:
            entry = {"computedHash": value, "commit": "a" * 40}
            path.write_text(json.dumps({"version": 2, "skills": {"hig": entry}}))

        lock(project_skills.installed_hash(skill.parent))
        self.assertEqual(self.report(), "")
        (skill.parent / "metadata.json").write_text("{}")
        self.assertEqual(self.report(), "")
        skill.write_text("My version")
        self.assertIn("edited by hand: hig", self.report())
        lock("")
        self.assertIn("edited by hand: hig", self.report())

    def test_new_hashes_match_the_examples_in_the_skills_tool_readme(self):
        folder = self.base / "example"
        (folder / "docs").mkdir(parents=True)
        (folder / "SKILL.md").write_bytes(b"a\r\n")
        (folder / "docs/b.md").write_bytes(b"b\n")
        (folder / "__pycache__").mkdir()
        (folder / "__pycache__/x.pyc").write_bytes(b"x")
        (folder / "loop").symlink_to(folder)
        (folder / "gone").symlink_to("nowhere")
        (folder / "outside").symlink_to(self.config)
        expected = "b22c4d22aa319d2924312fa18fcbfedc88fa89c74dbd8f298c683e1caf7b7f24"
        self.assertEqual(project_skills.installed_hash(folder), expected)

    def test_a_listed_plugin_is_not_installed(self):
        self.packages("firebase")
        self.write()
        self.assertIn("aren't installed", self.report())
        self.install()
        # A project's list wins over personal settings, so a plugin can be off everywhere else.
        trust = self.config.read_text()
        self.config.write_text(trust + '[plugins."firebase@firebase"]\nenabled = false\n')
        self.assertEqual(self.report(), "")

    def test_personal_settings_override_the_list(self):
        self.ready("next")
        plugin = '[plugins."expo@claude-plugins-official"]\nenabled = true\n'
        self.config.write_text(self.config.read_text() + plugin)
        self.assertIn("turn on plugins this project leaves off: expo", self.report())

    def test_an_untrusted_project_is_reported(self):
        self.ready("next")
        self.config.write_text("")
        self.assertIn("until", self.report())
        self.assertIn("is trusted", self.report())

    def test_a_worktree_uses_the_main_checkouts_trust(self):
        self.ready("next")
        self.git("add", ".")
        author = ["-c", "user.name=a", "-c", "user.email=a@example.com"]
        self.git(*author, "commit", "-qm", "x", "--no-verify")
        self.git("worktree", "add", "-q", str(self.base / "tree"))
        self.assertIsNone(project_skills.report(self.base / "tree"))

    def test_other_owners_and_plain_folders_are_left_alone(self):
        self.packages("firebase")
        self.git("remote", "set-url", "origin", "https://github.com/someone/app.git")
        self.assertEqual(self.report(), "")
        self.assertIsNone(project_skills.report(self.base))

    def test_personal_skill_updates_stay_out_of_startup(self):
        source = self.base / "animate"
        source.mkdir()
        (source / "SKILL.md").write_text("Old")
        groups = self.codex / "local/skill-groups"
        (groups / "sources").mkdir(parents=True)
        (groups / "sources/animate").symlink_to(source)
        (groups / "installed.json").write_text(json.dumps({"script": "/groups.py"}))
        self.assertIsNone(project_skills.report(self.base))
        os.utime(source / "SKILL.md", (4e9, 4e9))
        self.assertIsNone(project_skills.report(self.base))
        self.ready("firebase")
        self.assertEqual(self.report(), "")
        self.lock_skill().unlink()
        report = self.report()
        self.assertIn("Listed skills are missing: hig", report)
        self.assertNotIn("groups.py", report)

    def commit(self) -> str:
        self.git("add", "-A")
        author = ["-c", "user.name=a", "-c", "user.email=a@example.com"]
        self.git(*author, "commit", "-qm", "x", "--no-verify")
        command = ["git", "-C", str(self.repo), "rev-parse", "HEAD"]
        return subprocess.run(command, capture_output=True, text=True, check=True).stdout.strip()

    def fill(self, size: int, name: str = "big") -> None:
        """Add a skill of this project's own that takes up about this much of the list."""
        for part in range(size // 1000):
            folder = self.repo / ".agents/skills" / f"{name}-{part}"
            folder.mkdir(parents=True)
            text = f"---\nname: {name}-{part}\ndescription: {'x' * 950}\n---\n"
            (folder / "SKILL.md").write_text(text)

    def size(self, base: str | None = None) -> tuple[bool, str]:
        return project_skills.check_size(self.project(), base)

    def test_a_list_that_fits_can_grow_until_the_limit(self):
        self.ready("next")
        base = self.commit()
        self.write(extra=["supabase"])
        fits, text = self.size(base)
        self.assertTrue(fits)
        self.assertIn("Largest: Vercel", text.replace("vercel", "Vercel"))
        self.fill(30_000)
        fits, text = self.size(base)
        self.assertFalse(fits)
        self.assertIn("over the limit of 40,000", text)
        self.assertIn("skill-list-limit = ", text)
        with mock.patch("builtins.print"):
            self.assertEqual(project_skills.check(self.project(), base), 1)
            self.assertEqual(project_skills.check(self.project()), 0)

    def test_a_list_already_over_the_limit_can_only_shrink(self):
        self.ready("next")
        self.fill(40_000)
        base = self.commit()
        self.assertIn("this change adds nothing", self.size(base)[1])
        self.write(extra=["supabase"])
        self.assertFalse(self.size(base)[0])
        self.write(without=["vercel"])
        self.assertTrue(self.size(base)[0])

    def test_a_project_can_raise_its_limit_with_a_reason(self):
        self.ready("next")
        base = self.commit()
        self.fill(40_000)
        config = self.repo / ".codex/config.toml"
        text = config.read_text()
        config.write_text("# skill-list-limit = 90000\n" + text)
        self.assertFalse(self.size(base)[0])
        config.write_text("# skill-list-limit = 90,000 This app needs its design skills\n" + text)
        self.assertTrue(self.size(base)[0])

    def test_skills_that_only_run_when_named_take_no_space(self):
        self.ready("next")
        before = sum(project_skills.list_sizes(self.project()).values())
        self.fill(1_000)
        policy = self.repo / ".agents/skills/big-0/agents/openai.yaml"
        policy.parent.mkdir()
        policy.write_text("policy:\n  allow_implicit_invocation: false\n")
        self.assertEqual(sum(project_skills.list_sizes(self.project()).values()), before)

    def test_an_oversized_list_fails_when_there_is_nothing_to_compare_with(self):
        self.ready("next")
        self.fill(40_000)
        fits, text = self.size("0" * 40)
        self.assertFalse(fits)
        self.assertIn("isn't here to compare with", text)

    def test_a_project_without_a_list_has_no_size(self):
        self.packages("next")
        self.fill(60_000)
        self.assertEqual(self.size(), (True, ""))

    def test_fixtures_do_not_count_as_a_stack(self):
        (self.repo / "tests/fixtures").mkdir(parents=True)
        self.packages("firebase")
        (self.repo / "package.json").rename(self.repo / "tests/fixtures/package.json")
        self.assertEqual(self.project().detect(), [])

    def test_the_hook_prints_context_or_nothing_and_never_fails(self):
        def run(stdin: str) -> str:
            environment = {**os.environ, "CODEX_HOME": str(self.codex)}
            environment.pop("CLAUDE_PROJECT_DIR", None)
            result = subprocess.run(
                [sys.executable, str(HOOK)],
                input=stdin,
                env=environment,
                capture_output=True,
                text=True,
                check=True,
            )
            return result.stdout

        self.packages("firebase")
        output = json.loads(run(json.dumps({"cwd": str(self.repo)})))
        self.assertIn("Firebase", output["hookSpecificOutput"]["additionalContext"])
        self.ready("firebase")
        self.assertEqual(run(json.dumps({"cwd": str(self.repo)})), "")
        self.assertEqual(run("not json"), "")

    def test_hashes_match_the_skills_cli(self):
        lock = json.loads((ROOT / "skills-lock.json").read_text())
        self.assertEqual(lock["version"], 2)
        self.assertGreater(len(lock["skills"]), 30)
        project = project_skills.open_project(ROOT)
        assert project
        self.assertEqual(project.skill_problems()[1], [])

    def test_the_stack_file_uses_full_plugin_names(self):
        stacks = json.loads(project_skills.STACKS.read_text())
        names = [name for s in stacks["stacks"] for name in s["needs"] + s.get("also", [])]
        names += stacks["everyProject"] + stacks["extras"] + list(stacks["names"])
        for name in names:
            self.assertRegex(name, r"^[\w-]+@[\w-]+$")


if __name__ == "__main__":
    unittest.main()
