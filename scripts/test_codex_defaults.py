"""Machine checks must not depend on an optional Claude Code installation."""

import json
import os
import tempfile
import unittest
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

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

    def test_deferred_updates_are_not_current(self):
        self.assertEqual(update_skill_locks.no_change_status([], []), "current")
        self.assertEqual(update_skill_locks.no_change_status([], ["held"]), "deferred")
        self.assertEqual(update_skill_locks.no_change_status(["x"], ["held"]), "drift-reported")
