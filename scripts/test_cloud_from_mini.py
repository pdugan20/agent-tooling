"""Exercise cloud-from-mini.sh with a stand-in for the connection to the Mini."""

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
CONNECTION = """import os, sys
with open(os.environ["HOME"] + "/asked", "a") as asked:
    asked.write(" ".join(sys.argv[1:]) + "\\n")
os.execvp("git", ["git", "upload-pack", os.environ["HOME"] + "/source"])
"""


class CloudFromMiniTests(unittest.TestCase):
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
        tools = self.base / "tools 100%"
        tools.mkdir()
        shutil.copy(SCRIPTS / "cloud-from-mini.sh", tools)
        (tools / "mini_ssh.py").write_text(CONNECTION)
        self.script = tools / "cloud-from-mini.sh"
        self.source = self.base / "source"
        self.git(self.base, "init", "--quiet", "--initial-branch=main", str(self.source))
        self.commit("one")
        self.workspace = self.base / "workspace"
        self.workspace.mkdir()
        self.checkout = self.workspace / "notes"

    def git(self, folder, *args):
        return subprocess.run(
            ["git", *args], cwd=folder, env=self.env, check=True, capture_output=True, text=True
        ).stdout.strip()

    def commit(self, name):
        self.git(self.source, "commit", "--quiet", "--allow-empty", "-m", name)

    def run_script(self, *args):
        return subprocess.run(
            ["bash", str(self.script), *args], env=self.env, capture_output=True, text=True
        )

    def test_clones_a_missing_checkout_and_keeps_it_current(self):
        result = self.run_script("notes", str(self.workspace))
        self.assertEqual(result.returncode, 0, result.stderr)
        asked = (self.base / "asked").read_text()
        self.assertIn("~/.local/bin/cloud-serve-repo notes", asked)
        self.commit("two")
        update = subprocess.run(
            ["bash", str(SCRIPTS / "cloud-update.sh"), str(self.workspace)],
            env=self.env,
            capture_output=True,
            text=True,
        )
        self.assertIn("notes: new commits: 1", update.stdout, update.stderr)

    def test_moves_an_existing_checkout_without_losing_its_files(self):
        self.git(self.base, "clone", "--quiet", str(self.source), str(self.checkout))
        (self.checkout / "draft").write_text("mine")
        self.assertEqual(self.run_script("notes", str(self.workspace)).returncode, 0)
        self.assertEqual((self.checkout / "draft").read_text(), "mine")
        self.assertIn(
            "cloud-serve-repo notes", self.git(self.checkout, "remote", "get-url", "origin")
        )

    def test_changes_nothing_when_the_mini_is_away(self):
        self.git(self.base, "clone", "--quiet", str(self.source), str(self.checkout))
        before = (self.checkout / ".git/config").read_text()
        self.source.rename(self.base / "away")
        self.assertEqual(self.run_script("notes", str(self.workspace)).returncode, 1)
        self.assertEqual((self.checkout / ".git/config").read_text(), before)

    def test_cannot_push(self):
        self.git(self.base, "clone", "--quiet", str(self.source), str(self.checkout))
        self.git(self.checkout, "config", "remote.origin.pushurl", str(self.source))
        self.run_script("notes", str(self.workspace))
        self.git(self.checkout, "commit", "--quiet", "--allow-empty", "-m", "mine")
        for extra in ("--dry-run", "--quiet"):
            with self.subTest(extra), self.assertRaises(subprocess.CalledProcessError):
                self.git(self.checkout, "push", extra, "origin", "HEAD:refs/heads/mine")
        self.assertEqual(self.git(self.source, "branch", "--list", "mine"), "")

    def test_refuses_an_unsafe_name(self):
        for name in ("", "../notes", "notes; id", "--help", "a b"):
            with self.subTest(name):
                self.assertEqual(self.run_script(name, str(self.workspace)).returncode, 2)
        self.assertFalse((self.base / "asked").exists())


if __name__ == "__main__":
    unittest.main()
