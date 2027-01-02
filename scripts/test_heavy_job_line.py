"""Check which commands join the waiting line, and that the rest stay as they are."""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HOOK = Path(__file__).resolve().parents[1] / "global/hooks/heavy_job_line.py"
SPEC = importlib.util.spec_from_file_location("heavy_job_line", HOOK)
assert SPEC and SPEC.loader
heavy_job_line = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(heavy_job_line)

# The part that should join the line, inside the whole command.
HEAVY = {
    "npm test": "npm test",
    "npm run verify": "cd x && npm run verify 2>&1 | tail -5; sleep 300",
    "pnpm -C www run typecheck": "FOO=1 pnpm -C www run typecheck",
    "pnpm -w test": "pnpm -w test",
    "pnpm exec vitest run": "pnpm exec vitest run",
    "npx vitest run --config vitest.config.ts": "npx vitest run --config vitest.config.ts",
    "uv run --locked scripts/check": "uv run --locked scripts/check > ../log 2>&1; echo done=$?",
    "timeout 600 go test -v ./...": "timeout 600 go test -v ./...",
    "make lint": "cd backend && make lint",
    "xcodebuild -scheme App test": "xcodebuild -scheme App test",
    "python3 -m unittest discover -s tests -v": "python3 -m unittest discover -s tests -v",
    "npm run build": "if ! npm run build; then echo no; fi",
    "bash scripts/ci-scripts-check.sh all": "bash scripts/ci-scripts-check.sh all",
    "playwright test": "playwright test",
    "swift test": "time swift test",
    "./node_modules/.bin/tsc -b": "(cd a && ./node_modules/.bin/tsc -b)",
}
LIGHT = [
    "ls -la",
    'git commit -m "npm test"',
    "echo npm test",
    "pnpm exec vitest run src/a.test.ts",
    "oxlint src/a.ts",
    "npm run lint:markdown",
    "npm ci",
    "go test ./archtest",
    "python3 -m unittest tests.test_x",
    "cat <<EOF\nnpm test\nEOF",
    "tsc --version",
    "tsc -w",
    "vitest --watch",
    "xcodebuild -list",
    'tmux new-session -d "npm test"',
    "grep -rn vitest .",
    "# npm test",
    "x=$(npm test)",
    "memory-guard run -- npm test",
    "echo 'unfinished",
]


class HeavyJobLine(unittest.TestCase):
    def test_puts_only_the_heavy_part_in_line(self) -> None:
        for part, command in HEAVY.items():
            with self.subTest(command=command):
                changed = heavy_job_line.rewrite(command, "/g/memory-guard")
                self.assertIsNotNone(changed)
                before, _, after = changed.partition("/g/memory-guard run --label ")
                self.assertEqual(before + after.partition(" -- ")[2], command)
                self.assertTrue(after.partition(" -- ")[2].startswith(part))

    def test_leaves_everything_else_alone(self) -> None:
        for command in LIGHT:
            with self.subTest(command=command):
                self.assertIsNone(heavy_job_line.rewrite(command, "/g/memory-guard"))

    def run_hook(self, event: object, guard: bool = True) -> str:
        with tempfile.TemporaryDirectory() as folder:
            state, program = Path(folder) / "state.json", Path(folder) / "memory-guard"
            if guard:
                program.write_text(
                    '#!/bin/sh\nwhile [ "$1" != -- ]; do shift; done; shift; exec "$@"\n'
                )
                program.chmod(0o755)
            state.write_text(json.dumps({"command": str(program)}))
            result = subprocess.run(
                [sys.executable, str(HOOK)],
                input=event if isinstance(event, str) else json.dumps(event),
                env={**os.environ, "MEMORY_GUARD_STATE": str(state)},
                capture_output=True,
                text=True,
                check=True,
            )
            if not result.stdout:
                return ""
            answer = json.loads(result.stdout)["hookSpecificOutput"]
            self.assertEqual(answer["permissionDecision"], "allow")
            self.assertEqual(answer["updatedInput"]["workdir"], "/tmp")
            # Codex runs the field it sent, so the change has to be in that one.
            self.assertEqual(set(answer["updatedInput"]), set(event["tool_input"]))
            command = answer["updatedInput"].get("command") or answer["updatedInput"]["cmd"]
            return subprocess.run(["bash", "-c", command], capture_output=True, text=True).stdout

    def test_the_changed_command_runs_the_same(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            check = Path(folder) / "scripts/check"
            check.parent.mkdir()
            check.write_text('#!/bin/sh\necho "ran $A $1"; exit 3\n')
            check.chmod(0o755)
            command = f"cd {folder} && A=1 scripts/check 'two words' | cat; echo \"$A end\""
            for tool, key in (("Bash", "command"), ("exec_command", "cmd")):
                with self.subTest(tool=tool):
                    given = {key: command, "workdir": "/tmp"}
                    output = self.run_hook({"tool_name": tool, "tool_input": given})
                    self.assertEqual(output, "ran 1 two words\n end\n")

    def test_stays_quiet_when_it_cannot_help(self) -> None:
        given = {"command": "npm test", "workdir": "/tmp"}
        self.assertEqual(self.run_hook({"tool_name": "Bash", "tool_input": given}, guard=False), "")
        self.assertEqual(self.run_hook({"tool_name": "apply_patch", "tool_input": given}), "")
        self.assertEqual(self.run_hook("not json"), "")


if __name__ == "__main__":
    unittest.main()
