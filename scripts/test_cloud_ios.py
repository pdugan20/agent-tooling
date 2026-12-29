"""Exercise the first-run command using disposable homes and no real downloads."""

import os
import pwd
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/cloud-ios.sh"
COMMON = ("hig", "swift-concurrency", "swift-testing", "widgetkit")


class CloudIosTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.home = self.base / "home"
        self.bin = self.home / ".local/bin"
        self.bin.mkdir(parents=True)
        self.app = self.base / "App with spaces"
        self.skills = self.app / ".agents/skills"
        self.links = self.home / ".agents/skills"
        for name in (*COMMON, "storekit", "private-workflow"):
            (self.skills / name).mkdir(parents=True)
            (self.skills / name / "SKILL.md").write_text(name)
        self.system = self.base / "system"
        self.system.mkdir()
        self.env = {"HOME": str(self.home), "PATH": f"{self.bin}:{self.system}:/usr/bin:/bin"}
        self.stub("uname", "echo Linux x86_64")
        self.stub("swift", "echo Swift version 6.4.4")
        self.stub("curl", 'touch "$HOME/download"; exit 92')
        self.identity = {}
        if os.geteuid() == 0:
            self.use_unprivileged_child()

    def use_unprivileged_child(self):
        try:
            account = pwd.getpwnam("nobody")
            self.identity = dict(user=account.pw_uid, group=account.pw_gid, extra_groups=[])
            self.base.chmod(0o711)
            for folder in (self.home, self.bin.parent, self.bin):
                os.chown(folder, account.pw_uid, account.pw_gid)
            access = subprocess.run(
                ["test", "-r", str(SCRIPT)], cwd=self.app, env=self.env, **self.identity
            )
        except (KeyError, PermissionError) as error:
            self.skipTest(f"Cannot run an unprivileged installer in this container: {error}")
        if access.returncode:
            self.skipTest("The unprivileged user cannot access this checkout")

    def stub(self, name, content, directory=None):
        path = (directory or self.bin) / name
        path.write_text(f"#!/bin/sh\n{content}\n")
        path.chmod(0o755)

    def run_cloud(self, *args, ok=True):
        result = subprocess.run(
            ["bash", str(SCRIPT), *args],
            cwd=self.app,
            env=self.env,
            text=True,
            capture_output=True,
            **self.identity,
        )
        self.assertEqual(result.returncode == 0, ok, result.stdout + result.stderr)
        return result.stdout + result.stderr

    def test_rerun_selects_only_reviewed_skills(self):
        self.stub("node", "echo v26.13.0")
        self.stub("npm", "echo 11.20.0")
        self.run_cloud("--node")
        self.stub("mktemp", "exit 1")
        self.stub("ln", "exit 1")
        self.run_cloud("--node")
        for name in (*COMMON, "storekit"):
            self.assertEqual((self.links / name).resolve(), self.skills / name)
        self.assertTrue((self.links / "swiftui-pro/SKILL.md").is_file())
        self.assertFalse((self.links / "private-workflow").exists())
        self.assertFalse((self.home / "download").exists())
        self.assertEqual((self.home / ".codex/AGENTS.md").resolve(), ROOT / "global/AGENTS.md")

    def test_missing_skill_and_existing_guide_are_preserved(self):
        (self.skills / "hig/SKILL.md").unlink()
        self.assertIn("hig", self.run_cloud(ok=False))
        (self.skills / "hig/SKILL.md").write_text("hig")
        guide = self.home / ".codex/AGENTS.md"
        guide.parent.mkdir(exist_ok=True)
        if self.identity:
            os.chown(guide.parent, self.identity["user"], self.identity["group"])
        guide.write_text("keep")
        self.assertIn("Refusing", self.run_cloud(ok=False))
        self.assertEqual(guide.read_text(), "keep")
        self.assertFalse((self.home / "download").exists())

    def test_wrong_host_rejected_before_any_changes(self):
        self.stub("uname", "echo Darwin arm64")
        self.assertIn("Linux", self.run_cloud(ok=False))
        self.assertFalse(self.links.exists())
        self.assertFalse((self.home / "download").exists())

    def test_corrupt_download_cannot_reach_extraction(self):
        (self.bin / "swift").unlink()
        self.stub("swift", "exit 1", self.system)
        self.stub("curl", 'printf "invalid archive"')
        self.stub("sha256sum", 'cat > "$HOME/check"; exit 1')
        self.stub("tar", 'touch "$HOME/extract"')
        self.run_cloud(ok=False)
        self.assertIn("15e73fd7", (self.home / "check").read_text())
        self.assertFalse((self.home / "extract").exists())
        self.assertFalse((self.bin / "swift").exists())
        self.assertEqual(list(self.bin.parent.glob("cloud-ios.*")), [])

    def test_conflicting_tool_and_newly_restricted_skill(self):
        self.stub("node", "echo v24.0.0")
        before = (self.bin / "node").read_bytes()
        self.assertIn("Refusing", self.run_cloud("--node", ok=False))
        self.assertEqual((self.bin / "node").read_bytes(), before)
        self.assertFalse((self.home / "download").exists())
        (self.app / ".agents/owner-approved-skills.txt").write_text("# approval required\nhig\n")
        self.assertIn("owner", self.run_cloud(ok=False))

    def test_preserves_unrelated_links_and_handles_nonlogin_path(self):
        self.links.mkdir(parents=True)
        if self.identity:
            os.chown(self.links, self.identity["user"], self.identity["group"])
        extra = self.links / "shadcn"
        extra.symlink_to(ROOT / ".agents/skills/shadcn")
        self.run_cloud()
        self.assertTrue(extra.is_symlink())
        self.stub("uname", "echo Linux x86_64", self.system)
        self.env["PATH"] = f"{self.system}:/usr/bin:/bin"
        self.run_cloud()

    def test_installs_archives_and_recovers_missing_links(self):
        (self.bin / "swift").unlink()
        for name in ("swift", "node"):
            self.stub(name, "exit 1", self.system)
        tools = {
            "usr/bin/swift": "Swift version 6.4.4",
            "usr/bin/swiftc": "ok",
            "bin/node": "v26.13.0",
            "bin/npm": "11",
            "bin/npx": "ok",
        }
        with tarfile.open(self.home / "fixture.tar", "w") as archive:
            for path, version in tools.items():
                self.stub("fake", f"echo {version}")
                archive.add(self.bin / "fake", arcname=f"release/{path}")
        if sys.platform == "darwin":
            self.stub("mv", 'shift 2; /bin/mv "$@"')
        self.stub("curl", 'cat "$HOME/fixture.tar"')
        self.stub("sha256sum", 'cat >> "$HOME/checks"')
        self.run_cloud("--node")
        for name in ("swiftc", "node", "npx"):
            (self.bin / name).unlink()
        self.stub("curl", "exit 1")
        self.run_cloud("--node")
        for path in tools:
            self.assertTrue((self.bin / Path(path).name).is_symlink())
        self.assertEqual(len((self.home / "checks").read_text().splitlines()), 2)
