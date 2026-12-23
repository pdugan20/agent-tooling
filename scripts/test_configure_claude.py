from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

MODULE_PATH = Path(__file__).with_name("configure-claude.py")
SPEC = importlib.util.spec_from_file_location("configure_claude", MODULE_PATH)
assert SPEC and SPEC.loader
configure_claude = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(configure_claude)


class ConfigureClaudeTests(unittest.TestCase):
    def test_removes_retired_superpowers_fork(self) -> None:
        data = {
            "enabledPlugins": {
                "unrelated@example": True,
                "superpowers@superpowers-configured": True,
            },
            "skillOverrides": {
                "production-hardening": "user-invocable-only",
                "strict-tdd": "user-invocable-only",
                "unrelated-skill": "name-only",
            },
        }

        updated = configure_claude.update_settings(data)

        self.assertIs(updated["enabledPlugins"]["unrelated@example"], True)
        self.assertNotIn("superpowers@claude-plugins-official", updated["enabledPlugins"])
        self.assertNotIn("superpowers@superpowers-configured", updated["enabledPlugins"])
        self.assertNotIn("strict-tdd", updated["skillOverrides"])
        self.assertNotIn("production-hardening", updated["skillOverrides"])
        self.assertEqual(updated["skillOverrides"]["unrelated-skill"], "name-only")

    def test_conflicting_official_plugin_is_preserved_without_mutation(self):
        data = {"enabledPlugins": {"superpowers@claude-plugins-official": True}}
        with self.assertRaisesRegex(ValueError, "Existing settings were preserved"):
            configure_claude.update_settings(data)
        self.assertEqual(data, {"enabledPlugins": {"superpowers@claude-plugins-official": True}})

    def test_output_style_is_selected(self) -> None:
        self.assertEqual(configure_claude.update_settings({})["outputStyle"], "simple-english")

    def test_output_style_replaces_a_previous_choice(self) -> None:
        # The style is managed, not merely defaulted: a stale value from an earlier
        # release must not survive, or a machine keeps writing in the old style.
        data = {"outputStyle": "explanatory"}

        self.assertEqual(configure_claude.update_settings(data)["outputStyle"], "simple-english")

    def test_agents_md_hook_is_installed_once_and_preserves_other_hooks(self) -> None:
        hook = Path("/checkout/global/hooks/agents_md_context.py")
        stale = "python3 /old/checkout/global/hooks/agents_md_context.py"
        data = {
            "hooks": {
                "Stop": [{"hooks": [{"type": "command", "command": "python3 /x/stop_check.py"}]}],
                "SessionStart": [
                    {"hooks": [{"type": "command", "command": "echo unrelated"}]},
                    {"hooks": [{"type": "command", "command": stale}]},
                ],
            }
        }

        configure_claude.update_settings(data, hook)
        updated = configure_claude.update_settings(data, hook)

        session_start = updated["hooks"]["SessionStart"]
        commands = [entry["command"] for group in session_start for entry in group["hooks"]]
        project_skills = f"python3 {configure_claude.PROJECT_SKILLS_HOOK}"
        self.assertEqual(commands, ["echo unrelated", f"python3 {hook}", project_skills])
        self.assertEqual(
            [group.get("matcher") for group in session_start[1:]],
            ["startup|clear|compact", "startup"],
        )
        self.assertIn("Stop", updated["hooks"])

    def test_agents_md_hook_command_quotes_paths_with_spaces(self) -> None:
        hook = Path("/Users/me/Mobile Documents/agent-tooling/global/hooks/agents_md_context.py")

        updated = configure_claude.update_settings({}, hook)

        command = updated["hooks"]["SessionStart"][0]["hooks"][0]["command"]
        self.assertEqual(command, f"python3 '{hook}'")

    def test_default_agents_md_hook_points_at_this_checkout(self) -> None:
        self.assertTrue(configure_claude.AGENTS_MD_HOOK.is_file())

    def test_push_scope_hook_is_installed_once_for_bash(self) -> None:
        agents = Path("/checkout/global/hooks/agents_md_context.py")
        push = Path("/checkout/global/hooks/agent_push_scope.py")
        data = {
            "hooks": {
                "PreToolUse": [
                    {"matcher": "Bash", "hooks": [{"type": "command", "command": "echo mine"}]},
                    {
                        "matcher": "Bash",
                        "hooks": [
                            {"type": "command", "command": "python3 /old/agent_push_scope.py"}
                        ],
                    },
                ]
            }
        }

        configure_claude.update_settings(data, agents, push)
        updated = configure_claude.update_settings(data, agents, push)

        groups = updated["hooks"]["PreToolUse"]
        commands = [entry["command"] for group in groups for entry in group["hooks"]]
        self.assertEqual(commands, ["echo mine", f"python3 {push}"])
        self.assertEqual(groups[-1]["matcher"], "Bash")
        self.assertEqual(groups[-1]["hooks"][0]["timeout"], 30)

    def test_default_push_scope_hook_points_at_this_checkout(self) -> None:
        self.assertTrue(configure_claude.PUSH_SCOPE_HOOK.is_file())

    def test_pr_link_stop_hook_is_installed_once_without_a_matcher(self) -> None:
        agents = Path("/checkout/global/hooks/agents_md_context.py")
        push = Path("/checkout/global/hooks/agent_push_scope.py")
        link = Path("/checkout/global/hooks/pr_link_check.py")
        motion = Path("/checkout/global/hooks/motion_review.py")
        data = {
            "hooks": {
                "Stop": [
                    {
                        "hooks": [
                            {"type": "command", "command": "python3 /x/simple_english_check.py"}
                        ]
                    },
                    {"hooks": [{"type": "command", "command": "python3 /old/pr_link_check.py"}]},
                ]
            }
        }

        configure_claude.update_settings(data, agents, push, link, motion)
        updated = configure_claude.update_settings(data, agents, push, link, motion)

        groups = updated["hooks"]["Stop"]
        commands = [entry["command"] for group in groups for entry in group["hooks"]]
        self.assertEqual(
            commands,
            ["python3 /x/simple_english_check.py", f"python3 {link}"],
        )
        self.assertNotIn("matcher", groups[1])
        self.assertTrue(configure_claude.PR_LINK_HOOK.is_file())

    def test_motion_review_hook_is_installed_once_and_leaves_stop(self) -> None:
        agents = Path("/checkout/global/hooks/agents_md_context.py")
        push = Path("/checkout/global/hooks/agent_push_scope.py")
        link = Path("/checkout/global/hooks/pr_link_check.py")
        motion = Path("/checkout/global/hooks/motion_review.py")
        data = {
            "hooks": {
                "PostToolUse": [
                    {
                        "matcher": "Edit",
                        "hooks": [{"type": "command", "command": "python3 /old/motion_review.py"}],
                    }
                ],
                "Stop": [
                    {"hooks": [{"type": "command", "command": "python3 /old/motion_review.py"}]},
                ],
            }
        }

        configure_claude.update_settings(data, agents, push, link, motion)
        updated = configure_claude.update_settings(data, agents, push, link, motion)

        post = updated["hooks"]["PostToolUse"]
        self.assertEqual(len(post), 1)
        self.assertEqual(post[0]["matcher"], configure_claude.MOTION_REVIEW_HOOK_MATCHER)
        self.assertEqual(post[0]["hooks"][0]["command"], f"python3 {motion}")
        stop_commands = [group["hooks"][0]["command"] for group in updated["hooks"]["Stop"]]
        self.assertEqual(stop_commands, [f"python3 {link}"])
        self.assertTrue(configure_claude.MOTION_REVIEW_HOOK.is_file())


if __name__ == "__main__":
    unittest.main()
