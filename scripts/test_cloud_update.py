"""Exercise cloud-update.sh against local repositories."""

import hashlib
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "cloud-update.sh"
REFERENCE = SCRIPT.parents[1] / "global/reference"
NOTE = (REFERENCE / "cloud-start-note.md").read_text()
STAMP = re.search(r"--note ([0-9a-f]{8})", NOTE)[1]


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

    def gh(self, answer):
        """Put a stand-in gh first on PATH. It counts how often it's asked."""
        folder = self.base / "bin"
        folder.mkdir(exist_ok=True)
        (folder / "gh").write_text(f'#!/bin/bash\necho "$*" >>"$HOME/asked"\n{answer}\n')
        (folder / "gh").chmod(0o755)
        (folder / "sleep").write_text("#!/bin/bash\n")
        (folder / "sleep").chmod(0o755)
        self.env["PATH"] = f"{folder}:{os.environ['PATH']}"
        self.env["CODEX_ENVIRONMENT_ID"] = "example"

    def test_says_who_gh_is_signed_in_as(self):
        self.gh("echo someone")
        self.assertIn("GitHub: gh is signed in as someone", self.update())

    def test_reports_gh_that_cannot_sign_in(self):
        self.gh("echo 'gh: Bad credentials (HTTP 401)' >&2; exit 1")
        self.assertIn("gh can't sign in", self.update(code=1))
        self.assertEqual(len((self.base / "asked").read_text().splitlines()), 2)

    def test_does_not_blame_the_sign_in_for_an_outage(self):
        self.gh("echo 'gh: Server Error (HTTP 502)' >&2; exit 1")
        result = self.update(code=1)
        self.assertIn("couldn't check gh's sign-in: gh: Server Error (HTTP 502)", result)
        self.assertNotIn("can't sign in", result)

    def test_leaves_gh_alone_outside_cloud(self):
        self.gh("exit 1")
        del self.env["CODEX_ENVIRONMENT_ID"]
        self.assertNotIn("GitHub:", self.update())

    def test_the_stamp_changes_with_the_note(self):
        text = NOTE.replace(f"--note {STAMP}", "--note ").encode()
        self.assertEqual(
            STAMP, hashlib.sha256(text).hexdigest()[:8], "The note changed, so use the new stamp"
        )

    def test_an_old_note_is_reported(self):
        self.assertNotIn("old copy", self.update("--note", STAMP))
        for old in (["--note", "00000000"], ["--note"], [str(self.workspace)]):
            with self.subTest(old=old):
                self.assertIn("old copy of the start note", self.update(*old, code=1))

    def test_ends_with_the_rules(self):
        rules = (REFERENCE / "cloud-chat-rules.md").read_text()
        self.assertTrue(self.update("--note", STAMP).endswith(rules))

    def update(self, *args, code=0):
        result = subprocess.run(
            ["bash", str(SCRIPT), str(self.workspace), *(args or ["--note", STAMP])],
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
