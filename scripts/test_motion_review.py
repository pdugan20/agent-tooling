from __future__ import annotations

import importlib.util
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

MODULE_PATH = Path(__file__).resolve().parents[1] / "global/hooks/motion_review.py"
SPEC = importlib.util.spec_from_file_location("motion_review", MODULE_PATH)
assert SPEC and SPEC.loader
motion_review = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(motion_review)

MENU_PATCH = (
    "*** Begin Patch\n*** Update File: components/Nav.tsx\n@@\n"
    "-  transition: 'transform 260ms cubic-bezier(0.34, 1.25, 0.5, 1)'\n"
    "+  transition: 'transform 150ms var(--motion-ease-out)'\n*** End Patch"
)


class TouchesMotionTests(unittest.TestCase):
    def test_codex_patch_that_changes_a_transition_counts(self) -> None:
        self.assertTrue(motion_review.touches_motion("apply_patch", {"command": MENU_PATCH}))

    def test_claude_edit_of_a_motion_spring_counts(self) -> None:
        edit = {
            "file_path": "/repo/Card.tsx",
            "new_string": "transition={{ type: 'spring', bounce: 0 }}",
        }
        self.assertTrue(motion_review.touches_motion("Edit", edit))

    def test_edit_without_motion_is_ignored(self) -> None:
        edit = {"file_path": "/repo/Card.tsx", "new_string": "const title = 'Writing';"}
        self.assertFalse(motion_review.touches_motion("Edit", edit))

    def test_shell_search_for_motion_is_ignored(self) -> None:
        self.assertFalse(
            motion_review.touches_motion("Bash", {"command": "rg -n transition components"})
        )

    def test_shell_write_of_motion_counts(self) -> None:
        command = "cat > styles/menu.css <<'EOF'\n.menu { transition: scale 150ms; }\nEOF"
        self.assertTrue(motion_review.touches_motion("Bash", {"command": command}))

    def test_docs_that_describe_motion_are_ignored(self) -> None:
        patch = (
            "*** Begin Patch\n*** Update File: AGENTS.md\n@@\n"
            "+Menus use a 150ms transition.\n*** End Patch"
        )
        self.assertFalse(motion_review.touches_motion("apply_patch", {"command": patch}))

    def test_other_tools_are_ignored(self) -> None:
        self.assertFalse(motion_review.touches_motion("Read", {"file_path": "/repo/motion.css"}))


class SessionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        patcher = mock.patch.object(motion_review, "STATE_DIR", Path(self.directory.name))
        patcher.start()
        self.addCleanup(patcher.stop)

    def run_hook(self, payload: dict) -> tuple[int, str, str]:
        stdout, stderr = io.StringIO(), io.StringIO()
        with (
            mock.patch("sys.stdin", io.StringIO(json.dumps(payload))),
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            code = motion_review.main()
        return code, stdout.getvalue(), stderr.getvalue()

    def edit(self) -> tuple[int, str, str]:
        return self.run_hook(
            {
                "hook_event_name": "PostToolUse",
                "session_id": "s1",
                "tool_name": "apply_patch",
                "tool_input": {"command": MENU_PATCH},
            }
        )

    def stop(self, message: str, active: bool = False) -> tuple[int, str, str]:
        return self.run_hook(
            {
                "hook_event_name": "Stop",
                "session_id": "s1",
                "last_assistant_message": message,
                "stop_hook_active": active,
            }
        )

    def test_first_motion_edit_gets_the_standards_and_later_ones_a_reminder(self) -> None:
        code, stdout, _ = self.edit()
        self.assertEqual(code, 0)
        context = json.loads(stdout)["hookSpecificOutput"]["additionalContext"]
        self.assertIn("review-animations", context)
        self.assertIn("0.95-0.97", context)
        _, again, _ = self.edit()
        self.assertEqual(
            json.loads(again)["hookSpecificOutput"]["additionalContext"],
            motion_review.SHORT_CONTEXT,
        )

    def test_reply_without_review_is_sent_back_once(self) -> None:
        self.edit()
        code, stdout, stderr = self.stop("The menu now opens on hover. Take a look.")
        self.assertEqual((code, stdout), (2, ""))
        self.assertIn("review-animations", stderr)
        self.assertEqual(self.stop("The menu now opens on hover.", active=True)[0], 0)

    def test_reply_with_review_passes_and_clears_the_session(self) -> None:
        self.edit()
        self.assertEqual(self.stop("review-animations findings: none blocking. Approve.")[0], 0)
        self.assertEqual(self.stop("Unrelated follow-up.")[0], 0)
        self.edit()
        self.assertEqual(self.stop("Changed the menu again.")[0], 2)

    def test_session_without_motion_edits_is_never_stopped(self) -> None:
        self.assertEqual(self.stop("Done.")[0], 0)

    def test_unreadable_input_never_fails_the_turn(self) -> None:
        with mock.patch("sys.stdin", io.StringIO("not json")):
            self.assertEqual(motion_review.main(), 0)


if __name__ == "__main__":
    unittest.main()
