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
        self.writer = self.skill("agent-tooling", "writer")

    def skill(self, repo, name):
        folder = self.workspace / repo / ".agents/skills" / name
        folder.mkdir(parents=True)
        (folder / "SKILL.md").write_text("---\nname: x\ndescription: Does x.\n---\n")
        return folder

    def link(self, folder):
        (self.links / folder.name).symlink_to(folder)

    def find(self):
        ready, missing, left_out = cloud_skills.find(self.workspace, self.home, self.tooling)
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
