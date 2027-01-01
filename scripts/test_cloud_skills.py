"""Exercise cloud_skills.py against a made-up Cloud computer."""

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

    def skill(self, repo, name):
        folder = self.workspace / repo / ".agents/skills" / name
        folder.mkdir(parents=True)
        (folder / "SKILL.md").write_text("---\nname: x\ndescription: Does x.\n---\n")
        return folder

    def link(self, folder):
        (self.links / folder.name).symlink_to(folder)

    def find(self):
        found, missing, left_out = cloud_skills.find(self.workspace, self.home, self.tooling)
        return sorted(found), missing, left_out

    def test_lists_linked_and_project_skills(self):
        self.link(self.skill("agent-tooling", "writer"))
        self.skill("agent-tooling", "not-selected")
        self.skill("app", "app-tests")
        self.assertEqual(self.find(), (["app-tests", "writer"], [], []))

    def test_names_a_missing_everyday_skill_and_a_broken_link(self):
        (self.links / "gone").symlink_to(self.workspace / "nowhere")
        self.assertEqual(self.find(), ([], ["gone", "writer"], []))

    def test_names_a_new_skill_beside_an_installed_one(self):
        self.link(self.skill("agent-tooling", "writer"))
        plugin = self.workspace / "plugins/one/skills"
        for name in ("installed", "new"):
            (plugin / name).mkdir(parents=True)
            (plugin / name / "SKILL.md").write_text("")
        self.link(plugin / "installed")
        self.assertEqual(self.find(), (["installed", "writer"], [], ["new"]))

    def test_reads_short_and_folded_descriptions(self):
        for text in (
            "---\nname: x\ndescription: Use it well.\n---\n",
            "---\ndescription: >-\n  Use it\n  well.\nname: x\n---\n",
            '---\ndescription: "Use it well."\n---\n',
        ):
            self.assertEqual(cloud_skills.description(text), "Use it well.")
        self.assertEqual(cloud_skills.description("# No front matter"), "no description")

    def test_marks_skills_that_wait_to_be_named(self):
        folder = self.skill("app", "deploy")
        self.assertFalse(cloud_skills.named_only(folder, "---\nname: x\n---\n"))
        self.assertTrue(cloud_skills.named_only(folder, "disable-model-invocation: true\n"))
        (folder / "agents").mkdir()
        (folder / "agents/openai.yaml").write_text("policy:\n  allow_implicit_invocation: false\n")
        self.assertTrue(cloud_skills.named_only(folder, ""))


if __name__ == "__main__":
    unittest.main()
