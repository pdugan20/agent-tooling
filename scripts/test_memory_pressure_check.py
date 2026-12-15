from __future__ import annotations

import datetime as dt
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

MODULE_PATH = Path(__file__).resolve().parents[1] / "global/hooks/memory_pressure_check.py"
SPEC = importlib.util.spec_from_file_location("memory_pressure_check", MODULE_PATH)
assert SPEC and SPEC.loader
memory_pressure_check = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(memory_pressure_check)

NOW = dt.datetime(2026, 12, 15, 17, 0, tzinfo=dt.timezone(dt.timedelta(0)))


class MemoryPressureCheckTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name).resolve()
        self.repo = self.base / "worktrees/task/repo"
        (self.repo / ".git").mkdir(parents=True)
        (self.repo / "app/www").mkdir(parents=True)
        self.other = self.base / "worktrees/other/repo"
        (self.other / ".git").mkdir(parents=True)
        self.state_path = self.base / "alert-state.json"

    def write_state(self, minutes_ago: int = 2, **fields: object) -> None:
        checked = (NOW - dt.timedelta(minutes=minutes_ago)).astimezone(
            dt.timezone(dt.timedelta(hours=-8))
        )
        state = {
            "checked_at": checked.isoformat(timespec="seconds"),
            "numbers": {"swap_used_gib": 4.0},
            "alerting": False,
            "reasons": [],
            "servers": [],
            "heavy_jobs": {"wrapped": [], "unwrapped": []},
            "heavy_job_limit": 2,
            "command": "/opt/tools/memory-guard",
        }
        state.update(fields)
        self.state_path.write_text(json.dumps(state))

    def check(self, cwd: Path | None = None) -> str | None:
        return memory_pressure_check.check(self.state_path, cwd or self.repo, NOW)

    def server(self, cwd: Path, port: int, memory: int = 1400, age: float = 3.0) -> dict:
        return {"ports": [port], "cwd": str(cwd), "age_hours": age, "memory_mib": memory}

    def test_silent_without_a_state_file(self) -> None:
        self.assertIsNone(self.check())

    def test_silent_when_the_state_file_is_unreadable(self) -> None:
        self.state_path.write_text("{not json")
        self.assertIsNone(self.check())

    def test_silent_when_the_state_is_stale(self) -> None:
        self.write_state(minutes_ago=45, alerting=True, reasons=["swap 22 GiB used"])
        self.assertIsNone(self.check())

    def test_silent_when_memory_is_fine_and_nothing_runs_here(self) -> None:
        self.write_state(servers=[self.server(self.other / "www", 3459)])
        self.assertIsNone(self.check())

    def test_warns_about_pressure_with_the_command_limit_and_running_jobs(self) -> None:
        self.write_state(
            alerting=True,
            reasons=["swap 22.4 GiB used"],
            heavy_job_limit=1,
            heavy_jobs={
                "wrapped": [{"label": "pnpm typecheck", "cwd": str(self.other)}],
                "unwrapped": [{"label": "xcodebuild -scheme App", "memory_mib": 3100}],
            },
        )

        context = self.check()

        assert context is not None
        self.assertIn("short on memory (swap 22.4 GiB used)", context)
        self.assertIn("/opt/tools/memory-guard run -- <command>", context)
        self.assertIn("The limit is 1 heavy job(s)", context)
        self.assertIn("pnpm typecheck", context)
        self.assertIn("xcodebuild -scheme App (3.0 GB)", context)

    def test_lists_servers_from_this_checkout_only(self) -> None:
        self.write_state(
            servers=[
                self.server(self.repo / "app/www", 3463, memory=1581, age=19.6),
                self.server(self.other / "www", 3459),
            ]
        )

        context = self.check(self.repo / "app/www")

        assert context is not None
        self.assertIn("port 3463 (up 20 h, 1.5 GB)", context)
        self.assertNotIn("3459", context)
        self.assertNotIn("short on memory", context)

    def test_home_directory_sessions_get_no_server_list(self) -> None:
        self.write_state(servers=[self.server(Path.home() / "anything", 3000)])
        self.assertIsNone(self.check(Path.home()))

    def test_long_server_lists_are_capped(self) -> None:
        servers = [self.server(self.repo, 4000 + index, memory=200) for index in range(9)]
        self.write_state(servers=servers)

        context = self.check()

        assert context is not None
        self.assertIn("and 3 more", context)
        self.assertIn("200 MB", context)

    def test_main_reads_the_session_cwd_and_prints_hook_output(self) -> None:
        now = dt.datetime.now().astimezone()
        self.state_path.write_text(
            json.dumps(
                {
                    "checked_at": now.isoformat(timespec="seconds"),
                    "alerting": True,
                    "reasons": ["swap 20.1 GiB used"],
                    "servers": [self.server(self.repo, 3463)],
                }
            )
        )
        result = subprocess.run(
            [sys.executable, str(MODULE_PATH)],
            input=json.dumps({"cwd": str(self.repo)}),
            capture_output=True,
            text=True,
            env={**os.environ, "MEMORY_GUARD_STATE": str(self.state_path)},
            check=True,
        )

        output = json.loads(result.stdout)["hookSpecificOutput"]
        self.assertEqual(output["hookEventName"], "SessionStart")
        self.assertIn("swap 20.1 GiB used", output["additionalContext"])
        self.assertIn("port 3463", output["additionalContext"])

    def test_main_is_silent_and_succeeds_on_bad_input(self) -> None:
        result = subprocess.run(
            [sys.executable, str(MODULE_PATH)],
            input="not json",
            capture_output=True,
            text=True,
            env={**os.environ, "MEMORY_GUARD_STATE": str(self.base / "missing.json")},
            check=True,
        )
        self.assertEqual(result.stdout, "")


if __name__ == "__main__":
    unittest.main()
