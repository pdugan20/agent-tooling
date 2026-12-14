"""Machine checks must not depend on an optional Claude Code installation."""

import json
import os
import subprocess
import tempfile
import unittest
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

import generate_catalog
import update_skill_locks


class CodexDefaults(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.codex = self.home / ".codex"
        self.codex.mkdir()
        self.claude = self.home / "other-profile"
        env = patch.dict(
            os.environ,
            {
                "HOME": str(self.home),
                "CODEX_HOME": str(self.codex),
                "CLAUDE_CONFIG_DIR": str(self.claude),
            },
        )
        env.start()
        self.addCleanup(env.stop)
        skill = self.claude / "skills/optional"
        skill.mkdir(parents=True)
        (skill / "SKILL.md").write_text("---\nname: optional\ndescription: Example\n---\n")

    def test_ownership_only_checks_claude_when_requested(self):
        command = ["python3", str(Path(__file__).with_name("check_skill_ownership.py"))]
        default = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(default.returncode, 0, default.stdout)
        optional = subprocess.run([*command, "--claude"], capture_output=True, text=True)
        self.assertIn("optional: untracked-resources", optional.stdout)
        self.assertEqual(optional.returncode, 1)

    def test_marketplace_source_is_independent_of_client(self):
        (self.codex / "config.toml").write_text(
            '[marketplaces.claude-plugins-official]\nlast_updated = "2020-01-01T00:00:00Z"\n'
        )
        for root in (self.claude, self.home / ".claude"):
            (root / "plugins").mkdir(parents=True)
            (root / "plugins/known_marketplaces.json").write_text(
                json.dumps({"extra": {"lastUpdated": "2020-01-01T00:00:00Z"}})
            )
        rows = update_skill_locks.plugin_freshness(datetime.now(UTC))
        self.assertEqual([row["marketplace"] for row in rows], ["claude-plugins-official"])

    def test_recent_refresh_covers_only_checked_marketplaces(self):
        (self.codex / "config.toml").write_text(
            '[marketplaces.firebase]\nlast_updated = "2020-01-01T00:00:00Z"\n'
            '[marketplaces.cloudflare]\nlast_updated = "2020-01-01T00:00:00Z"\n'
        )
        (self.codex / "local").mkdir()
        (self.codex / "local/marketplace-checks.json").write_text(
            json.dumps({"firebase": "2026-12-01T00:00:00Z"})
        )
        rows = update_skill_locks.plugin_freshness(datetime(2026, 12, 2, tzinfo=UTC))
        self.assertEqual([row["marketplace"] for row in rows], ["cloudflare"])
        self.assertEqual(
            len(update_skill_locks.plugin_freshness(datetime(2027, 1, 2, tzinfo=UTC))), 2
        )

    def test_runtime_catalog_only_calls_codex(self):
        with patch.object(
            generate_catalog, "run_json_command", return_value={"installed": []}
        ) as run:
            snapshot = generate_catalog.build_runtime_snapshot()
        run.assert_called_once_with(["codex", "plugin", "list", "--json"])
        self.assertEqual([row["runtime"] for row in snapshot["configuration"]], ["codex"])
        self.assertEqual(snapshot["items"], [])

    def test_deferred_updates_are_not_current(self):
        self.assertEqual(update_skill_locks.no_change_status([], []), "current")
        self.assertEqual(update_skill_locks.no_change_status([], ["held"]), "deferred")
        self.assertEqual(update_skill_locks.no_change_status(["x"], ["held"]), "drift-reported")
