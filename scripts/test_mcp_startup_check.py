from __future__ import annotations

import importlib.util
import json
import os
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest import mock

MODULE_PATH = Path(__file__).resolve().parents[1] / "global/hooks/mcp_startup_check.py"
SPEC = importlib.util.spec_from_file_location("mcp_startup_check", MODULE_PATH)
assert SPEC and SPEC.loader
mcp_startup_check = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(mcp_startup_check)

FAILED = (
    "2026-12-07T20:08:33.222Z warning [AppServerConnection] mcp_server_startup_status_updated "
    'error="MCP client for \\u0060mobilebuildmcp\\u0060 failed to start: No such file or directory '
    '(os error 2)" failureReason=null hostId=local server=mobilebuildmcp status=failed threadId=a'
)
READY = (
    "2026-12-09T20:10:37.571Z info [AppServerConnection] mcp_server_startup_status_updated "
    "error=null failureReason=null hostId=local server=mobilebuildmcp status=ready threadId=b"
)
STARTING = READY.replace("status=ready", "status=starting")
OTHER_FAILED = FAILED.replace("server=mobilebuildmcp", "server=scenario")


class McpStartupCheckTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name)
        self.manifest = self.base / "codex-mcp-servers.json"
        self.manifest.write_text(json.dumps({"mobilebuildmcp": {}, "xcode": {}}))
        self.logs = self.base / "logs"
        self.repo = self.base / "repo"
        (self.repo / ".git").mkdir(parents=True)
        self.codex_config = self.base / "codex-config.toml"

    def write_log(self, day: str, lines: list[str], mtime: int) -> None:
        path = self.logs / "2026/12" / day / f"codex-desktop-{day}-{mtime}.log"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(lines) + "\n")
        os.utime(path, (mtime, mtime))

    def check(self, effective: dict[str, bool] | None = None) -> str | None:
        return mcp_startup_check.check(
            self.manifest, self.logs, self.repo, lambda _cwd: effective, self.codex_config
        )

    def write_project_config(self, text: str) -> None:
        (self.repo / ".codex").mkdir(exist_ok=True)
        (self.repo / ".codex/config.toml").write_text(text)

    def test_warns_when_latest_status_of_a_managed_server_is_failed(self) -> None:
        self.write_log("07", [READY.replace("2026-12-09", "2026-12-06"), FAILED], 100)

        context = self.check()

        self.assertIsNotNone(context)
        self.assertIn("mobilebuildmcp", context)
        self.assertIn("No such file or directory", context)

    def test_silent_when_a_later_start_succeeded(self) -> None:
        self.write_log("07", [FAILED], 100)
        self.write_log("09", [READY, STARTING], 200)

        self.assertIsNone(self.check())

    def test_orders_by_event_time_not_file_order(self) -> None:
        # The older failure sits in the file written last; the newer start succeeded.
        self.write_log("09", [READY], 100)
        self.write_log("10", [FAILED.replace("2026-12-07", "2026-12-08")], 200)

        self.assertIsNone(self.check())

    def test_ignores_servers_outside_the_manifest(self) -> None:
        self.write_log("07", [OTHER_FAILED], 100)

        self.assertIsNone(self.check())

    def test_ignores_disabled_servers(self) -> None:
        self.manifest.write_text(json.dumps({"mobilebuildmcp": {"enabled": False}}))
        self.write_log("07", [FAILED], 100)

        self.assertIsNone(self.check())

    def test_silent_without_logs(self) -> None:
        self.assertIsNone(self.check())

    def test_project_config_switches_on_a_globally_disabled_server(self) -> None:
        self.manifest.write_text(json.dumps({"mobilebuildmcp": {"enabled": False}}))
        self.write_project_config("[mcp_servers.mobilebuildmcp]\nenabled = true\n")
        self.write_log("07", [FAILED], 100)

        self.assertIn("No such file or directory", self.check() or "")

    def test_codex_effective_config_takes_precedence_over_the_file_reader(self) -> None:
        # An untrusted project's file is ignored by Codex, so its answer wins.
        self.manifest.write_text(json.dumps({"mobilebuildmcp": {"enabled": False}}))
        self.write_project_config("[mcp_servers.mobilebuildmcp]\nenabled = true\n")
        self.write_log("07", [FAILED], 100)

        self.assertNotIn(
            "MCP startup problem", self.check(effective={"mobilebuildmcp": False}) or ""
        )
        self.assertIn("MCP startup problem", self.check(effective={"mobilebuildmcp": True}) or "")

    def test_apple_project_with_the_server_off_gets_the_switch_hint(self) -> None:
        self.manifest.write_text(json.dumps({"mobilebuildmcp": {"enabled": False}}))
        (self.repo / "App/App.xcodeproj").mkdir(parents=True)

        context = self.check() or ""

        self.assertIn("has an Xcode project", context)
        self.assertIn("If this session involves", context)
        self.assertIn("enabled = true", context)

    def test_apple_project_that_turns_the_server_off_gets_no_hint(self) -> None:
        self.manifest.write_text(json.dumps({"mobilebuildmcp": {"enabled": False}}))
        (self.repo / "App.xcodeproj").mkdir()
        self.write_project_config("[mcp_servers.mobilebuildmcp]\nenabled = false\n")

        self.assertIsNone(self.check(effective={"mobilebuildmcp": False}))

    def test_switch_that_codex_ignores_gets_the_trust_warning(self) -> None:
        # Codex skips the project file in an untrusted folder, so it reports the server off.
        self.manifest.write_text(json.dumps({"mobilebuildmcp": {"enabled": False}}))
        (self.repo / "App.xcodeproj").mkdir()
        self.write_project_config("[mcp_servers.mobilebuildmcp]\nenabled = true\n")

        context = self.check(effective={"mobilebuildmcp": False}) or ""

        self.assertIn("isn't applying it", context)
        self.assertIn(str(self.repo), context)
        self.assertNotIn("has an Xcode project", context)

    def test_switch_missing_from_codex_inventory_gets_the_trust_warning(self) -> None:
        # A server registered only by an ignored project file is absent from Codex's list.
        self.write_project_config("[mcp_servers.mobilebuildmcp]\nenabled = true\n")

        self.assertIn("isn't applying it", self.check(effective={}) or "")

    def test_switch_ignored_in_a_trusted_project_names_another_cause(self) -> None:
        self.write_project_config("[mcp_servers.mobilebuildmcp]\nenabled = true\n")
        self.codex_config.write_text(
            f'[projects."{self.repo.resolve()}"]\ntrust_level = "trusted"\n'
        )

        context = self.check(effective={"mobilebuildmcp": False}) or ""

        self.assertIn("even though", context)
        self.assertNotIn("Tell Patrick to trust", context)

    def test_unreadable_project_config_keeps_the_startup_warning(self) -> None:
        (self.repo / ".codex").mkdir()
        (self.repo / ".codex/config.toml").write_bytes(b"\xff\xfe enabled = true\n")
        self.write_log("07", [FAILED], 100)

        self.assertIn("MCP startup problem", self.check(effective={"mobilebuildmcp": True}) or "")

    def test_apple_project_with_the_server_on_gets_no_hint(self) -> None:
        self.manifest.write_text(json.dumps({"mobilebuildmcp": {"enabled": False}}))
        (self.repo / "App.xcodeproj").mkdir()
        self.write_project_config(
            '[mcp_servers."mobilebuildmcp"] # Apple tooling\nenabled = true\n'
        )

        self.assertIsNone(self.check())

    def test_toml_reader_takes_only_the_named_table(self) -> None:
        text = (
            "[mcp_servers.other]\nenabled = true\n\n"
            '[mcp_servers.mobilebuildmcp]\ncommand = "x"\nenabled = false\n'
        )

        self.assertFalse(mcp_startup_check.toml_enabled(text, "mobilebuildmcp"))
        self.assertIsNone(
            mcp_startup_check.toml_enabled("[other]\nenabled = true\n", "mobilebuildmcp")
        )

    def test_toml_reader_handles_dotted_keys_and_inline_tables(self) -> None:
        forms = {
            "mcp_servers.mobilebuildmcp.enabled = true\n": True,
            "[mcp_servers]\nmobilebuildmcp.enabled = false\n": False,
            '[mcp_servers]\nmobilebuildmcp = { command = "x", enabled = true }\n': True,
            "[[mcp_servers.mobilebuildmcp]]\nenabled = true\n": None,
        }
        for text, expected in forms.items():
            with self.subTest(text=text):
                self.assertEqual(mcp_startup_check.toml_enabled(text, "mobilebuildmcp"), expected)

    def write_real_spec(self) -> dict:
        spec = {
            "command": "npx",
            "args": ["--yes", "mobilebuildmcp@2.7.1", "mcp"],
            "enabled": False,
            "env": {"MOBILEBUILDMCP_SENTRY_DISABLED": "true"},
            "startup_timeout_sec": 120,
        }
        self.manifest.write_text(json.dumps({"mobilebuildmcp": spec}))
        return spec

    def test_switch_hint_gives_a_block_that_needs_no_global_entry(self) -> None:
        spec = self.write_real_spec()
        (self.repo / "App.xcodeproj").mkdir()
        block = mcp_startup_check.project_block(spec)

        self.assertIn(block, self.check(effective={"mobilebuildmcp": False}) or "")
        self.assertEqual(
            tomllib.loads(block)["mcp_servers"]["mobilebuildmcp"],
            {
                "command": "/bin/zsh",
                "args": ["-lc", "exec npx --yes mobilebuildmcp@2.7.1 mcp"],
                "enabled": True,
                "env": {"MOBILEBUILDMCP_SENTRY_DISABLED": "true"},
                "startup_timeout_sec": 120,
            },
        )

    def test_complete_project_block_is_silent(self) -> None:
        self.write_project_config(mcp_startup_check.project_block(self.write_real_spec()))

        self.assertIsNone(self.check(effective={"mobilebuildmcp": True}))

    def test_project_block_without_a_command_is_reported(self) -> None:
        self.write_real_spec()
        self.write_project_config("[mcp_servers.mobilebuildmcp]\nenabled = true\n")

        context = self.check(effective={"mobilebuildmcp": True}) or ""

        self.assertIn("has no command", context)
        self.assertIn('command = "/bin/zsh"', context)

    def test_older_branch_is_silent_once_the_default_branch_has_the_block(self) -> None:
        fixed = mcp_startup_check.project_block(self.write_real_spec())
        short = "[mcp_servers.mobilebuildmcp]\nenabled = true\n"
        self.write_project_config(short)

        for merged, silent in ((fixed, True), (short, False)):
            with (
                self.subTest(silent=silent),
                mock.patch.object(
                    mcp_startup_check, "default_branch_config_text", return_value=merged
                ),
            ):
                self.assertIs(self.check(effective={"mobilebuildmcp": True}) is None, silent)

    def test_a_comment_or_another_server_does_not_hide_a_missing_command(self) -> None:
        self.write_real_spec()
        self.write_project_config(
            '[mcp_servers.other]\ncommand = "npx"\nargs = ["mobilebuildmcp@2.7.1"]\n\n'
            "[mcp_servers.mobilebuildmcp]\n# use mobilebuildmcp@2.7.1\nenabled = true\n"
        )

        self.assertIn("has no command", self.check(effective={"mobilebuildmcp": True}) or "")

    def test_a_version_that_starts_the_same_is_still_different(self) -> None:
        block = mcp_startup_check.project_block(self.write_real_spec())
        self.write_project_config(block.replace("2.7.1", "2.7.10"))

        self.assertIn(
            "pins a different version", self.check(effective={"mobilebuildmcp": True}) or ""
        )

    def test_the_file_that_sets_the_switch_is_the_one_checked(self) -> None:
        block = mcp_startup_check.project_block(self.write_real_spec())
        nested = self.repo / "ios"
        (nested / ".codex").mkdir(parents=True)

        def check() -> str | None:
            return mcp_startup_check.check(
                self.manifest,
                self.logs,
                nested,
                lambda _cwd: {"mobilebuildmcp": True},
                self.codex_config,
            )

        (nested / ".codex/config.toml").write_text(block)
        self.assertIsNone(check())
        self.write_project_config(block)
        (nested / ".codex/config.toml").write_text(block.replace("2.7.1", "2.6.0"))
        self.assertIn(str(nested / ".codex/config.toml"), check() or "")

    def test_project_block_on_another_version_is_reported(self) -> None:
        block = mcp_startup_check.project_block(self.write_real_spec())
        self.write_project_config(block.replace("2.7.1", "2.6.0"))

        self.assertIn(
            "pins a different version", self.check(effective={"mobilebuildmcp": True}) or ""
        )


if __name__ == "__main__":
    unittest.main()
