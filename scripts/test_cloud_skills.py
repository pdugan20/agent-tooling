"""Exercise cloud_skills.py against a made-up Cloud computer."""

import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import cloud_skills


class CloudSkillsTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base = Path(temp.name).resolve()
        self.workspace, self.home = base / "workspace", base / "home"
        self.links = self.home / ".agents/skills"
        self.links.mkdir(parents=True)
        self.tooling = self.workspace / "agent-tooling"
        (self.tooling / "config").mkdir(parents=True)
        (self.tooling / "config/cloud-skills.txt").write_text("# everyday\nwriter\n")
        self.writer = self.skill("agent-tooling", "writer")

    def skill(self, repo, name):
        folder = self.workspace / repo / ".agents/skills" / name
        folder.mkdir(parents=True)
        (folder / "SKILL.md").write_text("---\nname: x\ndescription: Does x.\n---\n")
        return folder

    def link(self, folder):
        (self.links / folder.name).symlink_to(folder)

    def find(self, listed=None):
        ready, missing, left_out = cloud_skills.find(
            self.workspace, self.home, self.tooling, listed or {}
        )
        return list(ready.values()), missing, left_out

    def test_lists_what_setup_linked_and_names_the_rest(self):
        self.link(self.writer)
        self.link(self.skill("app", "linked"))
        self.skill("app", "needs-a-mac")
        self.skill("agent-tooling", "not-selected")
        ready = ["linked: Does x.", "writer: Does x."]
        self.assertEqual(self.find(), (ready, [], ["needs-a-mac"]))

    def test_names_a_missing_skill_a_broken_link_and_an_unreadable_file(self):
        (self.links / "gone").symlink_to(self.workspace / "nowhere")
        bad = self.skill("app", "bad")
        (bad / "SKILL.md").write_bytes(b"\xff\xfe\xff")
        self.link(bad)
        self.assertEqual(self.find(), ([], ["bad", "gone", "writer"], []))

    def test_a_project_skill_with_the_same_name_does_not_hide_a_missing_one(self):
        project = self.skill("app", "writer")
        self.assertEqual(self.find(), ([], ["writer"], []))
        self.link(project)
        self.assertEqual(self.find(), ([], ["writer"], []))

    def test_marks_skills_that_wait(self):
        self.link(self.writer)
        for name in ("both", "deploy", "research"):
            self.link(self.skill("app", name))
            if name != "research":
                settings = self.workspace / f"app/.agents/skills/{name}/agents/openai.yaml"
                settings.parent.mkdir()
                settings.write_text("policy:\n  allow_implicit_invocation: false\n")
        approval = self.workspace / "app/.agents/owner-approved-skills.txt"
        approval.write_text("# mine\nresearch # slow\nboth\n")
        ready = self.find()[0]
        self.assertEqual(ready[0], "both (named only, ask first): Does x.")
        self.assertEqual(ready[1], "deploy (named only): Does x.")
        self.assertEqual(ready[2], "research (ask first): Does x.")

    def listed(self, *folders, **values):
        skills = {folder.name: str(folder) for folder in folders}
        return {"projects": ["app"], "skills": skills, "needsMac": {}, "missing": [], **values}

    def test_links_what_the_list_names_and_drops_what_it_does_not(self):
        old, moved, kept = (self.skill("app", name) for name in ("old", "moved", "kept"))
        cloud_skills.link(
            self.listed(old, self.skill("before", "moved")), self.workspace, self.home
        )
        self.link(self.skill("app", "gone"))
        self.link(kept)
        (self.links / "broken").symlink_to(self.workspace / "nowhere")
        broken = self.skill("app", "broken")
        listed = self.listed(
            self.writer, moved, broken, needsMac={"film": "needs a Mac"}, retired=["gone"]
        )
        cloud_skills.link(listed, self.workspace, self.home)
        self.assertEqual((self.links / "moved").resolve(), moved)
        (self.links / "moved").unlink()
        self.link(self.skill("other", "moved"))
        cloud_skills.link(listed, self.workspace, self.home)
        self.assertEqual((self.links / "moved").resolve(), moved)
        # Somebody else made the link to kept, so it stays without being listed.
        names = sorted(path.name for path in self.links.iterdir())
        self.assertEqual(names, ["broken", "kept", "moved", "writer"])
        ready = ["broken: Does x.", "moved: Does x.", "writer: Does x."]
        self.assertEqual(self.find(listed), (ready, [], ["film"]))

    def test_names_a_listed_skill_that_is_missing_empty_or_hidden_by_another(self):
        named, empty = self.skill("app", "named"), self.skill("app", "empty")
        (empty / "SKILL.md").write_text("\n")
        # Copies outside the workspace belong to someone else, so they stay and don't count.
        for name in ("named", "lost"):
            self.link(self.skill("../elsewhere", name))
        away = self.skill("app", "away")
        (self.links / "away").symlink_to(self.home / "unplugged")
        listed = self.listed(named, empty, away, self.writer, missing=["lost"])
        cloud_skills.link(listed, self.workspace, self.home)
        self.assertEqual((self.links / "away").readlink(), self.home / "unplugged")
        (self.links / "away").unlink()
        (self.links / "writer").unlink()
        self.assertEqual(self.find(listed), ([], ["away", "empty", "lost", "named", "writer"], []))

    def test_drops_a_link_it_made_to_a_folder_outside_the_workspace(self):
        outside = self.skill("../cache", "bought")
        cloud_skills.link(self.listed(outside), self.workspace, self.home)
        cloud_skills.link(self.listed(), self.workspace, self.home)
        self.assertFalse((self.links / "bought").is_symlink())

    def test_an_empty_list_expects_nothing(self):
        self.link(self.writer)
        self.assertEqual(self.find(self.listed()), ([], [], []))

    def run_it(self):
        script = self.tooling / "scripts/cloud_skills.py"
        script.parent.mkdir(exist_ok=True)
        script.write_text(Path(cloud_skills.__file__).read_text())
        rules = self.tooling / "global/AGENTS.md"
        rules.parent.mkdir(exist_ok=True)
        rules.write_text("`no`\n## Load these when\n| Draw | `draw-rules`, `~/a.md` |\n## Next\n")
        return subprocess.run(
            [sys.executable, str(script), str(self.workspace)],
            env={"HOME": str(self.home)},
            capture_output=True,
            text=True,
        )

    def test_says_when_no_list_covers_the_project(self):
        self.link(self.writer)
        result = self.run_it()
        self.assertEqual(result.returncode, 3, result.stderr)
        self.assertIn("Skills ready: 1. Missing: none.\nProblem: No list covers", result.stdout)

    def test_sets_up_the_private_list_and_names_rules_it_leaves_out(self):
        listed = self.listed(self.writer, needsMac={"film": "needs a Mac"}, problems=[])
        script = self.workspace / cloud_skills.PROJECT_LISTS
        script.parent.mkdir(parents=True)
        script.write_text(f"print({json.dumps(listed)!r})\n")
        result = self.run_it()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Skills ready: 1. Missing: none.\nChecked against the list", result.stdout)
        self.assertIn("need a Mac: film.", result.stdout)
        self.assertIn("doesn't list them: draw-rules.", result.stdout)
        (self.writer / "SKILL.md").unlink()
        result = self.run_it()
        self.assertEqual(result.returncode, 3)
        self.assertIn("Missing: writer.", result.stdout)
        (self.links / "writer").unlink()
        listed["problems"] = ["Two skills are called writer"]
        script.write_text(f"print({json.dumps(listed)!r})\n")
        result = self.run_it()
        self.assertEqual(result.returncode, 1)
        self.assertIn("Problem: Two skills are called writer.", result.stdout)
        self.assertFalse((self.links / "writer").is_symlink())
        script.write_text("raise SystemExit('broken list')\n")
        result = self.run_it()
        self.assertEqual(result.returncode, 1)
        self.assertIn("broken list", result.stderr)

    def test_shared_rules_are_readable_and_reference_paths_resolve(self):
        root = cloud_skills.TOOLING
        self.assertTrue(cloud_skills.rules_mention(root), "Cannot find the shared skill table")
        paths = re.compile(
            r"(?:~/\.codex/reference/|agent-tooling/global/reference/)([\w./-]+\.md)"
        )
        for page in (root / "global").rglob("*.md"):
            for name in paths.findall(page.read_text()):
                self.assertTrue((root / "global/reference" / name).is_file(), f"{page}: {name}")

    def test_a_project_skill_can_satisfy_a_rule_outside_the_groups(self):
        script = self.workspace / cloud_skills.PROJECT_LISTS
        script.parent.mkdir(parents=True)
        listed = self.listed(self.skill("app", "draw-rules"), knownSkills=["writer"])
        script.write_text(f"print({json.dumps(listed)!r})\n")
        result = self.run_it()
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertNotIn("Problem:", result.stdout)
        self.assertNotIn("Outside this project", result.stdout)

    def test_known_omission_is_information_and_stale_rule_stops_before_linking(self):
        script = self.workspace / cloud_skills.PROJECT_LISTS
        script.parent.mkdir(parents=True)
        listed = self.listed(self.writer, knownSkills=["writer"])
        script.write_text(f"print({json.dumps(listed)!r})\n")
        result = self.run_it()
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("Unknown skill in shared rules: draw-rules", result.stdout)
        self.assertFalse((self.links / "writer").is_symlink())

        listed["knownSkills"].append("draw-rules")
        script.write_text(f"print({json.dumps(listed)!r})\n")
        result = self.run_it()
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("Outside this project's enabled groups: draw-rules", result.stdout)
        self.assertNotIn("Problem:", result.stdout)

    def test_reads_short_folded_and_long_descriptions(self):
        for text in (
            "---\nname: x\ndescription: Use it well.\n---\n",
            "---\ndescription: >-\n  Use it\n  well.\nname: x\n---\n",
            '---\ndescription: "Use it well."\n---\n',
        ):
            self.assertEqual(cloud_skills.description(text), "Use it well.")
        self.assertEqual(cloud_skills.description("# No front matter"), "no description")
        long = cloud_skills.description(f"---\ndescription: {'word ' * 99}\n---\n")
        self.assertLessEqual(len(long), 241)


if __name__ == "__main__":
    unittest.main()
