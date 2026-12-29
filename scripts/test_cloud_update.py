"""Exercise cloud-update.sh against local repositories."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "cloud-update.sh"


class CloudUpdateTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.env = {
            "PATH": os.environ["PATH"],
            "HOME": str(self.base),
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_AUTHOR_NAME": "Test",
            "GIT_AUTHOR_EMAIL": "test@example.com",
            "GIT_COMMITTER_NAME": "Test",
            "GIT_COMMITTER_EMAIL": "test@example.com",
        }
        self.source = self.base / "source"
        self.git(self.base, "init", "--quiet", "--initial-branch=trunk", str(self.source))
        self.commit(self.source, "one")
        self.workspace = self.base / "work space"
        self.workspace.mkdir()
        self.app = self.workspace / "app"
        self.git(self.base, "clone", "--quiet", str(self.source), str(self.app))
        # Cloud checkouts sit on a local branch called work.
        self.git(self.app, "checkout", "--quiet", "-b", "work")

    def git(self, folder, *args):
        return subprocess.run(
            ["git", *args], cwd=folder, env=self.env, check=True, capture_output=True, text=True
        ).stdout.strip()

    def commit(self, repo, name):
        (repo / name).write_text(name)
        self.git(repo, "add", name)
        self.git(repo, "commit", "--quiet", "-m", name)

    def update(self, code=0):
        result = subprocess.run(
            ["bash", str(SCRIPT), str(self.workspace)],
            env=self.env,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        return result.stdout + result.stderr

    def head(self, repo):
        return self.git(repo, "rev-parse", "HEAD")

    def test_moves_a_clean_checkout_forward(self):
        self.commit(self.source, "two")
        self.assertIn("app: new commits: 1", self.update())
        self.assertEqual(self.head(self.app), self.head(self.source))
        self.assertIn("app: new commits: 0", self.update())

    def test_keeps_edits_and_local_commits(self):
        self.commit(self.source, "two")
        before = self.head(self.app)
        (self.app / "draft").write_text("draft")
        self.assertIn("it has edits", self.update())
        self.assertEqual(self.head(self.app), before)
        self.commit(self.app, "draft")
        local = self.head(self.app)
        self.assertIn("aren't on trunk", self.update())
        self.assertEqual(self.head(self.app), local)

    def test_reports_a_merge_that_fails(self):
        self.commit(self.source, "two")
        (self.app / ".git/index.lock").touch()
        self.assertIn("couldn't move", self.update(code=1))

    def test_reports_an_unreachable_remote(self):
        self.git(self.app, "remote", "set-url", "origin", str(self.base / "missing"))
        self.assertIn("couldn't reach", self.update(code=1))


if __name__ == "__main__":
    unittest.main()
