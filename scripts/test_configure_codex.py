from __future__ import annotations

import contextlib
import importlib.util
import io
import re
import tempfile
import tomllib
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("configure-codex.py")
SPEC = importlib.util.spec_from_file_location("configure_codex", SCRIPT)
assert SPEC and SPEC.loader
configure_codex = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(configure_codex)


class ConfigureCodexTests(unittest.TestCase):
    MANAGED_MCP_SERVERS = {
        "mobilebuildmcp": {
            "command": "npx",
            "args": ["--yes", "mobilebuildmcp@2.7.1", "mcp"],
            "enabled": True,
            "env": {
                "MOBILEBUILDMCP_ENABLED_WORKFLOWS": "simulator,ui-automation,debugging",
                "MOBILEBUILDMCP_SENTRY_DISABLED": "true",
            },
            "startup_timeout_sec": 120,
            "tool_timeout_sec": 300,
        }
    }

    def test_disables_product_design_router_and_image_ideation(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            skills = (
                home / ".codex/plugins/cache/openai-curated-remote/product-design/0.1.52/skills"
            )
            for name in ("ideate", "index"):
                skill = skills / name / "SKILL.md"
                skill.parent.mkdir(parents=True, exist_ok=True)
                skill.write_text(f"---\nname: {name}\n---\n")

            original = 'model = "test"\n'
            updated = configure_codex.update_config(original, home)
            parsed = tomllib.loads(updated)

            disabled = {
                item["path"] for item in parsed["skills"]["config"] if item["enabled"] is False
            }
            expected = {str((skills / name / "SKILL.md").resolve()) for name in ("ideate", "index")}
            self.assertEqual(disabled, expected)
            self.assertEqual(configure_codex.update_config(updated, home), updated)

    def test_changes_existing_matching_override_to_disabled(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            skill = home / ".codex/.tmp/plugins/plugins/product-design/skills/ideate/SKILL.md"
            skill.parent.mkdir(parents=True, exist_ok=True)
            skill.write_text("---\nname: ideate\n---\n")
            original = (
                'project_doc_fallback_filenames = ["CLAUDE.md"]\n\n'
                "[[skills.config]]\n"
                f'path = "{skill.resolve()}"\n'
                "enabled = true\n"
            )

            updated = configure_codex.update_config(original, home)
            parsed = tomllib.loads(updated)

            self.assertFalse(parsed["skills"]["config"][0]["enabled"])

    def test_computer_use_repair_stays_in_selected_codex_home(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            custom = home / "custom-codex"
            for selected in (home / ".codex", custom):
                client = selected / configure_codex.COMPUTER_USE_SUFFIX
                client.parent.mkdir(parents=True)
                client.write_text("#!/bin/sh\nexit 0\n")
                client.chmod(0o755)
            original = (
                "[mcp_servers.computer-use]\n"
                f'command = "{configure_codex.RELATIVE_COMPUTER_USE_COMMAND}"\n'
            )
            updated = configure_codex.update_config(original, home, codex_home=custom)
            parsed = tomllib.loads(updated)
            self.assertEqual(
                parsed["mcp_servers"]["computer-use"]["command"],
                str(custom / configure_codex.COMPUTER_USE_SUFFIX),
            )
            (custom / configure_codex.COMPUTER_USE_SUFFIX).unlink()
            updated = configure_codex.update_config(original, home, codex_home=custom)
            self.assertEqual(
                tomllib.loads(updated)["mcp_servers"]["computer-use"]["command"],
                configure_codex.RELATIVE_COMPUTER_USE_COMMAND,
            )

    def test_disables_an_additional_repository_skill(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            nested_skill = home / "repo/.agents/skills/swiftui-pro/skills/swiftui-pro/SKILL.md"
            nested_skill.parent.mkdir(parents=True)
            nested_skill.write_text("---\nname: swiftui-pro\n---\n")

            updated = configure_codex.update_config("", home, (nested_skill,))
            parsed = tomllib.loads(updated)

            self.assertEqual(
                parsed["skills"]["config"],
                [{"path": str(nested_skill.resolve()), "enabled": False}],
            )

    def test_resolves_bare_mcp_command_and_leads_path_with_its_directory(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            bin_dir = Path(directory) / "node/bin"
            bin_dir.mkdir(parents=True)
            npx = bin_dir / "npx"
            npx.write_text("#!/bin/sh\n")
            npx.chmod(0o755)

            resolved = configure_codex.resolve_mcp_commands(
                self.MANAGED_MCP_SERVERS, search_path=str(bin_dir)
            )["mobilebuildmcp"]

            self.assertEqual(resolved["command"], str(npx))
            self.assertEqual(
                resolved["env"]["PATH"], f"{bin_dir}:{configure_codex.MCP_SYSTEM_PATH}"
            )
            self.assertEqual(resolved["env"]["MOBILEBUILDMCP_SENTRY_DISABLED"], "true")
            self.assertEqual(self.MANAGED_MCP_SERVERS["mobilebuildmcp"]["command"], "npx")

    def test_keeps_absolute_mcp_command_and_explicit_path(self) -> None:
        servers = {
            "circleci": {"command": "/opt/homebrew/bin/circleci", "args": ["mcp", "start"]},
            "custom": {"command": "custom-server", "env": {"PATH": "/custom"}},
        }
        with tempfile.TemporaryDirectory() as directory:
            custom = Path(directory) / "custom-server"
            custom.write_text("#!/bin/sh\n")
            custom.chmod(0o755)

            resolved = configure_codex.resolve_mcp_commands(servers, search_path=directory)

        self.assertEqual(resolved["circleci"], servers["circleci"])
        self.assertEqual(resolved["custom"]["command"], str(custom))
        self.assertEqual(resolved["custom"]["env"], {"PATH": "/custom"})

    def test_keeps_bare_mcp_command_missing_from_path_and_warns(self) -> None:
        with contextlib.redirect_stderr(io.StringIO()) as stderr:
            resolved = configure_codex.resolve_mcp_commands(
                self.MANAGED_MCP_SERVERS, search_path=""
            )

        self.assertEqual(resolved, self.MANAGED_MCP_SERVERS)
        self.assertIn("'npx' is not on PATH", stderr.getvalue())

    def test_keeps_existing_pin_when_command_is_missing_from_path(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            bin_dir = Path(directory) / "node/bin"
            bin_dir.mkdir(parents=True)
            npx = bin_dir / "npx"
            npx.write_text("#!/bin/sh\n")
            npx.chmod(0o755)

            with contextlib.redirect_stderr(io.StringIO()) as stderr:
                resolved = configure_codex.resolve_mcp_commands(
                    self.MANAGED_MCP_SERVERS,
                    search_path="",
                    configured={"mobilebuildmcp": {"command": str(npx)}},
                )["mobilebuildmcp"]

        self.assertEqual(resolved["command"], str(npx))
        self.assertEqual(resolved["env"]["PATH"], f"{bin_dir}:{configure_codex.MCP_SYSTEM_PATH}")
        self.assertEqual(stderr.getvalue(), "")

    def test_mcp_startup_hook_is_added_once_and_repointed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            old = Path("/old checkout/global/hooks/mcp_startup_check.py")
            new = Path("/new/global/hooks/mcp_startup_check.py")

            first = configure_codex.update_config("", home, mcp_startup_hook=old)
            moved = configure_codex.update_config(first, home, mcp_startup_hook=new)
            again = configure_codex.update_config(moved, home, mcp_startup_hook=new)

        hooks = tomllib.loads(again)["hooks"]["SessionStart"]
        self.assertEqual(again, moved)
        self.assertEqual(len(hooks), 1)
        self.assertEqual(hooks[0]["matcher"], "startup|resume")
        self.assertEqual(hooks[0]["hooks"][0]["command"], f"python3 {new}")

    def test_memory_pressure_hook_sits_beside_the_mcp_startup_hook(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            startup = Path("/repo/global/hooks/mcp_startup_check.py")
            old = Path("/old checkout/global/hooks/memory_pressure_check.py")
            new = Path("/repo/global/hooks/memory_pressure_check.py")

            first = configure_codex.update_config(
                "", home, mcp_startup_hook=startup, memory_pressure_hook=old
            )
            moved = configure_codex.update_config(
                first, home, mcp_startup_hook=startup, memory_pressure_hook=new
            )
            again = configure_codex.update_config(
                moved, home, mcp_startup_hook=startup, memory_pressure_hook=new
            )

        hooks = tomllib.loads(again)["hooks"]["SessionStart"]
        commands = [hook["hooks"][0]["command"] for hook in hooks]
        self.assertEqual(again, moved)
        self.assertEqual(commands, [f"python3 {startup}", f"python3 {new}"])
        self.assertEqual(hooks[1]["matcher"], "startup|resume")
        self.assertEqual(hooks[1]["hooks"][0]["timeout"], 5)

    def test_memory_pressure_hook_also_runs_after_shell_commands(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            motion = Path("/repo/global/hooks/motion_review.py")
            old = Path("/old checkout/global/hooks/memory_pressure_check.py")
            new = Path("/repo/global/hooks/memory_pressure_check.py")

            first = configure_codex.update_config(
                "", home, motion_review_hook=motion, memory_pressure_hook=old
            )
            moved = configure_codex.update_config(
                first, home, motion_review_hook=motion, memory_pressure_hook=new
            )
            again = configure_codex.update_config(
                moved, home, motion_review_hook=motion, memory_pressure_hook=new
            )

        hooks = tomllib.loads(again)["hooks"]["PostToolUse"]
        commands = [hook["hooks"][0]["command"] for hook in hooks]
        self.assertEqual(again, moved)
        self.assertEqual(commands, [f"python3 {motion}", f"python3 {new}"])
        self.assertEqual(hooks[1]["matcher"], configure_codex.PUSH_SCOPE_HOOK_MATCHER)
        self.assertEqual(hooks[1]["hooks"][0]["timeout"], 5)

    def test_adds_pinned_managed_mcp_server_idempotently(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            original = 'model = "test"\n'

            updated = configure_codex.update_config(
                original,
                home,
                managed_mcp_servers=self.MANAGED_MCP_SERVERS,
            )
            parsed = tomllib.loads(updated)

            self.assertEqual(
                parsed["mcp_servers"]["mobilebuildmcp"],
                self.MANAGED_MCP_SERVERS["mobilebuildmcp"],
            )
            self.assertEqual(
                configure_codex.update_config(
                    updated,
                    home,
                    managed_mcp_servers=self.MANAGED_MCP_SERVERS,
                ),
                updated,
            )

    def test_replaces_stale_managed_mcp_server_without_touching_neighbors(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            original = (
                "[mcp_servers.mobilebuildmcp]\n"
                'command = "npx"\n'
                'args = ["--yes", "mobilebuildmcp@latest", "mcp"]\n\n'
                "[mcp_servers.other]\n"
                'command = "other-server"\n'
            )

            updated = configure_codex.update_config(
                original,
                home,
                managed_mcp_servers=self.MANAGED_MCP_SERVERS,
            )
            parsed = tomllib.loads(updated)

            self.assertEqual(parsed["mcp_servers"]["other"]["command"], "other-server")
            self.assertEqual(
                parsed["mcp_servers"]["mobilebuildmcp"],
                self.MANAGED_MCP_SERVERS["mobilebuildmcp"],
            )

    def test_replaces_managed_mcp_server_without_consuming_array_tables(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            original = (
                "[mcp_servers.mobilebuildmcp]\n"
                'command = "npx"\n'
                'args = ["--yes", "mobilebuildmcp@latest", "mcp"]\n\n'
                "[[skills.config]]\n"
                'path = "/tmp/example/SKILL.md"\n'
                "enabled = false\n"
            )

            updated = configure_codex.update_config(
                original,
                home,
                managed_mcp_servers=self.MANAGED_MCP_SERVERS,
            )
            parsed = tomllib.loads(updated)

            self.assertEqual(
                parsed["skills"]["config"],
                [{"path": "/tmp/example/SKILL.md", "enabled": False}],
            )

    def test_push_scope_hook_is_added_once_beside_existing_hooks(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            original = (
                "[hooks.state]\n\n"
                "[[hooks.PreToolUse]]\n"
                'matcher = "^Bash$"\n\n'
                "[[hooks.PreToolUse.hooks]]\n"
                'type = "command"\n'
                'command = "/usr/bin/python3 /private/branch-naming/validate.py"\n\n'
                "[[skills.config]]\n"
                'path = "/tmp/example/SKILL.md"\n'
                "enabled = false\n"
            )
            old = Path("/old checkout/global/hooks/agent_push_scope.py")
            new = Path("/new/global/hooks/agent_push_scope.py")

            first = configure_codex.update_config(original, home, push_scope_hook=old)
            moved = configure_codex.update_config(first, home, push_scope_hook=new)
            again = configure_codex.update_config(moved, home, push_scope_hook=new)

            self.assertEqual(again, moved)
            parsed = tomllib.loads(moved)
            entries = parsed["hooks"]["PreToolUse"]
            self.assertEqual(len(entries), 2)
            self.assertIn("branch-naming", entries[0]["hooks"][0]["command"])
            self.assertEqual(entries[1]["hooks"][0]["command"], f"python3 {new}")
            self.assertEqual(entries[1]["hooks"][0]["timeout"], 30)
            self.assertRegex("exec_command", entries[1]["matcher"])
            self.assertRegex("functions.exec_command", entries[1]["matcher"])
            self.assertEqual(len(parsed["skills"]["config"]), 1)

    def test_push_scope_hook_update_keeps_sibling_commands_in_its_entry(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            first = configure_codex.update_config(
                "", home, push_scope_hook=Path("/old/agent_push_scope.py")
            )
            shared = first + (
                '\n[[hooks.PreToolUse.hooks]]\ntype = "command"\ncommand = "echo mine"\n'
            )

            updated = configure_codex.update_config(
                shared, home, push_scope_hook=Path("/new/agent_push_scope.py")
            )

            entry = tomllib.loads(updated)["hooks"]["PreToolUse"][0]
            commands = [hook["command"] for hook in entry["hooks"]]
            self.assertEqual(commands, ["python3 /new/agent_push_scope.py", "echo mine"])
            self.assertEqual(entry["hooks"][0]["timeout"], 30)

    def test_push_scope_hook_is_optional(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            updated = configure_codex.update_config("", Path(directory))
            self.assertNotIn("agent_push_scope", updated)
            self.assertTrue(configure_codex.PUSH_SCOPE_HOOK.is_file())

    def test_pr_link_stop_hook_is_added_once_beside_push_scope(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            push = Path("/new/global/hooks/agent_push_scope.py")
            old = Path("/old checkout/global/hooks/pr_link_check.py")
            new = Path("/new/global/hooks/pr_link_check.py")

            first = configure_codex.update_config("", home, push_scope_hook=push, pr_link_hook=old)
            moved = configure_codex.update_config(
                first, home, push_scope_hook=push, pr_link_hook=new
            )
            again = configure_codex.update_config(
                moved, home, push_scope_hook=push, pr_link_hook=new
            )

            self.assertEqual(again, moved)
            parsed = tomllib.loads(moved)
            stop = parsed["hooks"]["Stop"]
            self.assertEqual(len(stop), 1)
            self.assertNotIn("matcher", stop[0])
            self.assertEqual(stop[0]["hooks"][0]["command"], f"python3 {new}")
            self.assertEqual(stop[0]["hooks"][0]["timeout"], 10)
            self.assertEqual(len(parsed["hooks"]["PreToolUse"]), 1)
            self.assertTrue(configure_codex.PR_LINK_HOOK.is_file())

    def test_motion_review_matcher_covers_codex_shell_and_edit_tools(self) -> None:
        matcher = re.compile(configure_codex.MOTION_REVIEW_HOOK_MATCHER)
        for tool in (
            "Bash",
            "exec_command",
            "shell",
            "shell_command",
            "functions.exec_command",
            "apply_patch",
            "functions.apply_patch",
            "Edit",
            "Write",
        ):
            self.assertTrue(matcher.search(tool), tool)
        self.assertFalse(matcher.search("Read"))

    def test_motion_review_hook_is_added_once_and_leaves_stop(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            link = Path("/new/global/hooks/pr_link_check.py")
            old = Path("/old checkout/global/hooks/motion_review.py")
            new = Path("/new/global/hooks/motion_review.py")

            first = configure_codex.update_config(
                "", home, pr_link_hook=link, motion_review_hook=old
            )
            # Earlier versions also registered the hook for Stop.
            retired = (
                "[[hooks.Stop]]\n\n[[hooks.Stop.hooks]]\n"
                f'type = "command"\ncommand = "python3 {old}"\n'
            )
            shared = first.replace(
                "[[hooks.Stop.hooks]]", retired.split("\n\n", 1)[1] + "\n[[hooks.Stop.hooks]]", 1
            )
            for earlier in (first + "\n" + retired, retired + "\n" + first, shared):
                cleaned = configure_codex.update_config(
                    earlier, home, pr_link_hook=link, motion_review_hook=old
                )
                stops = tomllib.loads(cleaned)["hooks"]["Stop"]
                self.assertEqual(
                    [hook["command"] for entry in stops for hook in entry["hooks"]],
                    [f"python3 {link}"],
                )
            moved = configure_codex.update_config(
                first, home, pr_link_hook=link, motion_review_hook=new
            )
            again = configure_codex.update_config(
                moved, home, pr_link_hook=link, motion_review_hook=new
            )

            self.assertEqual(again, moved)
            parsed = tomllib.loads(moved)
            post = parsed["hooks"]["PostToolUse"]
            self.assertEqual(len(post), 1)
            self.assertEqual(post[0]["matcher"], configure_codex.MOTION_REVIEW_HOOK_MATCHER)
            self.assertEqual(post[0]["hooks"][0]["command"], f"python3 {new}")
            stop_commands = [entry["hooks"][0]["command"] for entry in parsed["hooks"]["Stop"]]
            self.assertEqual(stop_commands, [f"python3 {link}"])
            self.assertTrue(configure_codex.MOTION_REVIEW_HOOK.is_file())

    def test_renders_tool_allowlist_and_replaces_an_unrestricted_server(self) -> None:
        servers = {
            "circleci": {
                "command": "/opt/homebrew/bin/circleci",
                "args": ["mcp", "start"],
                "enabled": True,
                "enabled_tools": ["circleci_job_get", "circleci_job_output"],
            }
        }
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            original = (
                "[mcp_servers.circleci]\n"
                'command = "/opt/homebrew/bin/circleci"\n'
                'args = ["mcp", "start"]\n'
            )

            updated = configure_codex.update_config(original, home, managed_mcp_servers=servers)

            self.assertEqual(tomllib.loads(updated)["mcp_servers"]["circleci"], servers["circleci"])
            self.assertEqual(
                configure_codex.update_config(updated, home, managed_mcp_servers=servers),
                updated,
            )

    def test_rejects_invalid_tool_allowlists(self) -> None:
        base = {"command": "server", "args": []}
        for tools in ([], ["dup", "dup"], ["bad name"], "circleci_job_get"):
            with self.subTest(tools=tools), self.assertRaises(ValueError):
                configure_codex.update_config(
                    "",
                    Path("/tmp"),
                    managed_mcp_servers={"server": {**base, "enabled_tools": tools}},
                )


class ProjectDefaultTests(unittest.TestCase):
    def test_listed_plugins_follow_a_project_and_others_are_untouched(self) -> None:
        text = (
            '[plugins."expo@market"] # apps\n# For Expo\n  enabled=true # on\n\n'
            '[plugins."firebase@market"]\nenabled = false\n\n'
            '[plugins."other@market"]\nenabled = true\n'
        )
        updated = tomllib.loads(
            configure_codex.update_config(
                text, Path("/nowhere"), open_plugins=["expo@market", "firebase@market"]
            )
        )
        project_only = configure_codex.update_config(
            text, Path("/nowhere"), project_only_plugins=["expo@market"]
        )
        self.assertIs(tomllib.loads(project_only)["plugins"]["expo@market"]["enabled"], False)
        no_setting = '[plugins."expo@market"]\n\n[other]\nkey = 1\n'
        for _ in range(2):
            no_setting = configure_codex.update_config(
                no_setting, Path("/nowhere"), project_only_plugins=["expo@market"]
            )
        self.assertEqual(tomllib.loads(no_setting)["plugins"], {"expo@market": {"enabled": False}})
        self.assertEqual(
            updated["plugins"],
            {
                "expo@market": {},
                "firebase@market": {"enabled": False},
                "other@market": {"enabled": True},
            },
        )


if __name__ == "__main__":
    unittest.main()
