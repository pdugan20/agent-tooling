"""Check how the GitHub CLI is installed in Codex Cloud, with stand-ins for the download."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "cloud-gh.sh"


class CloudGh(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name).resolve()
        self.bin = self.home / ".local/bin"
        self.bin.mkdir(parents=True)
        self.fakes = self.home / "fakes"
        self.fakes.mkdir()
        self.fake("uname", "echo Linux x86_64")
        self.fake("sha256sum", "cat >/dev/null")
        # Stands in for curl by writing a small archive with the same layout as the release.
        self.fake(
            "curl",
            'echo run >>"$HOME/downloads"\n'
            'while [[ $1 != -o ]]; do shift; done\nwork=$(mktemp -d)\nmkdir -p "$work/gh_x/bin"\n'
            'printf "#!/bin/sh\\necho gh version 9.9.9\\n" >"$work/gh_x/bin/gh"\n'
            'chmod +x "$work/gh_x/bin/gh"\ntar -czf "$2" -C "$work" gh_x',
        )
        # macOS has no "mv -T".
        self.fake("mv", '[[ $1 == -T ]] && shift\nexec /bin/mv "$@"')

    def fake(self, name, body):
        path = self.fakes / name
        path.write_text(f"#!/usr/bin/env bash\n{body}\n")
        path.chmod(0o755)

    def install(self):
        path = f"{self.fakes}:{os.environ['PATH']}"
        return subprocess.run(
            ["bash", str(SCRIPT)],
            env={"HOME": str(self.home), "PATH": path},
            capture_output=True,
            text=True,
            check=False,
        )

    def test_installs_once_and_then_reuses_it(self):
        for _ in range(2):
            result = self.install()
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("9.9.9", result.stdout)
        self.assertEqual((self.home / "downloads").read_text(), "run\n")
        self.assertEqual(list((self.home / ".local").glob("gh-install.*")), [])

    def test_replaces_an_older_one_of_ours(self):
        old = self.home / ".local/gh-1.0.0/bin/gh"
        old.parent.mkdir(parents=True)
        old.write_text("#!/bin/sh\necho gh version 1.0.0\n")
        old.chmod(0o755)
        (self.bin / "gh").symlink_to(old)
        self.assertIn("9.9.9", self.install().stdout)

    def test_keeps_the_projects_own(self):
        own = self.bin / "gh"
        own.write_text("#!/bin/sh\necho gh version 2.101.0\n")
        own.chmod(0o755)
        self.assertIn("2.101.0", self.install().stdout)
        self.assertFalse((self.home / "downloads").exists())

    def test_a_wrong_checksum_installs_nothing(self):
        self.fake("sha256sum", "cat >/dev/null; exit 1")
        self.assertNotEqual(self.install().returncode, 0)
        self.assertFalse((self.bin / "gh").exists())


if __name__ == "__main__":
    unittest.main()
