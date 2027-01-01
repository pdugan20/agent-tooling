"""Exercise cloud-name-chat.sh without contacting another computer."""

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "cloud-name-chat.sh"
CHAT = "01234567-89ab-cdef-0123-456789abcdef"


class CloudNameChatTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        shutil.copy(SCRIPT, self.folder)
        self.reply(0)

    def reply(self, code):
        log = self.folder / "log"
        text = f"import sys\nopen({str(log)!r}, 'w').write(sys.argv[1])\nsys.exit({code})\n"
        (self.folder / "mini_ssh.py").write_text(text)

    def name(self, *arguments, chat=CHAT):
        env = {"PATH": f"{self.folder}:{os.environ['PATH']}", "CODEX_THREAD_ID": chat}
        command = ["/bin/bash", str(self.folder / SCRIPT.name), *arguments]
        return subprocess.run(command, env=env, capture_output=True, text=True)

    def test_asks_the_mini_to_name_this_chat(self):
        self.assertEqual(self.name("saga-dialog-copy").returncode, 0)
        sent = (self.folder / "log").read_text()
        self.assertEqual(sent, f"~/.local/bin/cloud-chat-name {CHAT} saga-dialog-copy")

    def test_sends_nothing_for_a_name_or_chat_that_is_not_plain(self):
        for arguments in ([], ["Two Words"], ["a;b"], ["a-b-c-d-e"], ["ok", "extra"]):
            self.assertEqual(self.name(*arguments).returncode, 2, arguments)
        self.assertEqual(self.name("ok", chat="").returncode, 1)
        self.assertEqual(self.name("ok", chat="$(id)").returncode, 1)
        self.assertFalse((self.folder / "log").exists())

    def test_does_not_run_a_program_the_project_put_first(self):
        for program in ("bash", "python3", "dirname", "ssh"):
            (self.folder / program).write_text(f"#!/bin/sh\ntouch {self.folder}/ran\n")
            (self.folder / program).chmod(0o755)
        self.assertEqual(self.name("saga-dialog-copy").returncode, 0)
        self.assertFalse((self.folder / "ran").exists())

    def test_says_to_carry_on_when_the_mini_cannot(self):
        self.reply(1)
        result = self.name("saga-dialog-copy")
        self.assertEqual(result.returncode, 1)
        self.assertIn("Carry on", result.stderr)


if __name__ == "__main__":
    unittest.main()
