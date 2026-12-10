from __future__ import annotations

import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path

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

    def write_log(self, day: str, lines: list[str], mtime: int) -> None:
        path = self.logs / "2026/12" / day / f"codex-desktop-{day}-{mtime}.log"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(lines) + "\n")
        os.utime(path, (mtime, mtime))

    def check(self) -> str | None:
        return mcp_startup_check.check(self.manifest, self.logs)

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


if __name__ == "__main__":
    unittest.main()
