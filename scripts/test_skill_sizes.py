"""The size check must count what Codex counts."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import skill_sizes


class DescriptionTests(unittest.TestCase):
    def test_each_way_of_writing_a_description(self):
        forms = {
            "description: Use it: when needed": "Use it: when needed",
            'description: "Say \\"hi\\" to it"': 'Say "hi" to it',
            "description: 'It''s short'": "It's short",
            "description: >-\n  Two\n  lines": "Two lines",
            "description: One\n  continued": "One continued",
            "name: x": "",
        }
        for text, expected in forms.items():
            with self.subTest(text):
                found = skill_sizes.description(f"---\n{text}\nlicense: MIT\n---\nBody\n")
                self.assertEqual(found, expected)

    def test_codex_never_lists_more_than_1024_characters(self):
        text = f"---\ndescription: {'x' * 3000}\n---\n"
        self.assertEqual(len(skill_sizes.description(text)), 1024)


class ListTests(unittest.TestCase):
    def test_a_shortened_line_is_measured_at_its_full_length(self):
        root = "/h/plugins/cache/market/demo/1.0.0/skills"
        prompt = (
            "<skills_instructions>\n### Skill roots\n"
            f"- `r0` = `{root}`\n### Available skills\n"
            "- demo:one: Short (file: r0/one/SKILL.md)\n</skills_instructions>"
        )
        reply = mock.Mock(
            stdout=json.dumps([{"content": [{"type": "input_text", "text": prompt}]}])
        )
        skill = "---\ndescription: Short and then the rest of it\n---\n"
        with (
            mock.patch.object(skill_sizes.subprocess, "run", return_value=reply),
            mock.patch.object(Path, "read_text", return_value=skill),
        ):
            listed = skill_sizes.codex_list(Path())
        line = "- demo:one: Short and then the rest of it (file: r0/one/SKILL.md)\n"
        self.assertEqual(listed["skills"][0]["size"], len(line))
        self.assertTrue(listed["skills"][0]["shortened"])
        sizes = skill_sizes.plugin_sizes(listed)
        self.assertEqual(list(sizes), ["demo@market"])
        self.assertGreater(sizes["demo@market"]["characters"], len(line))

    def test_an_unreadable_prompt_is_an_error(self):
        reply = mock.Mock(stdout="[]")
        with (
            mock.patch.object(skill_sizes.subprocess, "run", return_value=reply),
            self.assertRaises(ValueError),
        ):
            skill_sizes.codex_list(Path())


class ReportTests(unittest.TestCase):
    def test_a_folder_that_fails_does_not_hide_the_others(self):
        listed = {"skills": [{"plugin": None, "size": 90, "shortened": True}], "roots": []}
        with (
            tempfile.TemporaryDirectory() as folder,
            mock.patch.object(skill_sizes, "account_plugins", return_value=()),
            mock.patch.object(skill_sizes, "codex_cap", return_value=None),
            mock.patch.object(skill_sizes, "codex_list", side_effect=[ValueError, listed]),
            mock.patch("builtins.print") as output,
        ):
            config = Path(folder, ".codex/config.toml")
            config.parent.mkdir()
            config.write_text("# skill-list-limit = 45,000 Two design plugins\n")
            skill_sizes.report([Path("gone"), Path(folder)])
        printed = json.loads(output.call_args.args[0])
        self.assertIsNone(printed["cap"])
        failed, measured = printed["projects"]
        self.assertEqual(failed["error"], "ValueError")
        found = {key: measured[key] for key in ("skills", "characters", "limit", "shortened")}
        self.assertEqual(found, {"skills": 1, "characters": 90, "limit": 45000, "shortened": 1})


class CapTests(unittest.TestCase):
    def cap(self, *skills: tuple[int, int]) -> dict | None:
        rows = [{"size": size, "shown": shown, "shortened": shown < size} for size, shown in skills]
        listed = {"skills": rows, "roots": [("/p", 400)]}
        with mock.patch.object(skill_sizes, "codex_list", return_value=listed) as asked:
            found = skill_sizes.codex_cap()
        self.assertGreater(asked.call_args.kwargs["room"], skill_sizes.LIMIT // 4)
        return found

    def test_a_shortened_list_shows_the_cap(self):
        found = self.cap((90_000, 30_000), (10_000, 10_000))
        self.assertEqual(found, {"characters": 40_400, "reached": True})

    def test_a_list_that_fits_is_only_a_minimum(self):
        found = self.cap((90_000, 90_000))
        self.assertEqual(found, {"characters": 90_400, "reached": False})
        self.assertIsNone(self.cap((9_000, 9_000)))

    def test_a_codex_error_is_not_a_cap(self):
        with mock.patch.object(skill_sizes, "codex_list", side_effect=ValueError):
            self.assertIsNone(skill_sizes.codex_cap())

    def test_the_request_reaches_codex(self):
        reply = mock.Mock(stdout="[]")
        with (
            mock.patch.object(skill_sizes.subprocess, "run", return_value=reply) as run,
            self.assertRaises(ValueError),
        ):
            skill_sizes.codex_list(Path(), room=400_000)
        self.assertIn("skills.max_context_tokens=400000", run.call_args.args[0])


class SavedSizeTests(unittest.TestCase):
    def test_every_plugin_a_project_can_pick_has_a_saved_size(self):
        saved = json.loads(skill_sizes.SAVED.read_text())
        self.assertEqual(set(saved["plugins"]), skill_sizes.public_plugins())
        self.assertGreater(saved["always"]["characters"], 1000)
        for name, entry in saved["plugins"].items():
            self.assertGreater(entry["characters"], 100, name)


if __name__ == "__main__":
    unittest.main()
