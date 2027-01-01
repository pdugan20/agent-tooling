"""Exercise cloud-tools-path.sh with a temporary home folder."""

import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "cloud-tools-path.sh"


class CloudToolsPathTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.home = self.base / "home"
        self.home.mkdir()
        self.image = self.tools("image", "v24")
        self.pinned = self.tools("pinned $tools", "v26")
        self.startup = f'export PATH="{self.image}:$PATH"\n'
        (self.home / ".profile").write_text(self.startup)

    def tools(self, name, version):
        folder = self.base / name
        folder.mkdir()
        node = folder / "node"
        node.write_text(f"#!/bin/sh\necho {version}\n")
        node.chmod(0o755)
        return folder

    def bash(self, *args):
        return subprocess.run(
            ["bash", *map(str, args)],
            env={"HOME": str(self.home), "PATH": "/usr/bin:/bin"},
            capture_output=True,
            text=True,
        )

    def run_script(self, *folders, code=0):
        result = self.bash(SCRIPT, *folders)
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        return result.stdout + result.stderr

    def node(self, flag="-lc"):
        return self.bash(flag, "node").stdout.strip()

    def test_new_shells_use_the_pinned_node(self):
        self.assertEqual(self.node(), "v24")
        self.run_script(self.pinned)
        self.assertEqual(self.node(), "v26")
        self.assertEqual(self.node("-ic"), "v26")
        self.assertTrue((self.home / ".profile").read_text().startswith(self.startup))

    def test_running_it_again_replaces_the_list(self):
        self.run_script(self.pinned)
        before = (self.home / ".profile").read_text()
        self.run_script(self.tools("newer", "v27"), self.pinned)
        self.assertEqual(self.node(), "v27")
        self.assertEqual((self.home / ".profile").read_text(), before)

    def test_uses_the_startup_file_that_a_login_shell_reads(self):
        (self.home / ".bash_profile").write_text(self.startup)
        self.run_script(self.pinned)
        self.assertEqual(self.node(), "v26")
        self.assertEqual((self.home / ".profile").read_text(), self.startup)

    def test_says_when_another_startup_line_wins(self):
        for name in (".bashrc", ".profile"):
            self.run_script(self.pinned)
            path = self.home / name
            before = path.read_text()
            path.write_text(before + self.startup)
            self.assertIn(f"Check {path}", self.run_script(self.pinned, code=1))
            path.write_text(before)

    def test_refuses_a_folder_that_will_not_work(self):
        self.run_script(code=2)
        for folder in (self.base / "missing", "relative"):
            self.assertIn("Not a folder", self.run_script(folder, code=1))
        self.assertFalse((self.home / ".cloud-tools-path").exists())


if __name__ == "__main__":
    unittest.main()
