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
# A spreadsheet capture that doubles its PNG resolution, from the PAT-442 incident.
PNG_EXPORT_PATCH = (
    "*** Begin Patch\n*** Update File: build.mjs\n@@\n"
    '- const piece = await check.render({sheetName: name, range: r, scale: 1.0, format: "png"});\n'
    '+ const piece = await check.render({sheetName: name, range: r, scale: 2.0, format: "png"});\n'
    "*** End Patch"
)


def added_line_patch(path: str, line: str) -> str:
    return f"*** Begin Patch\n*** Update File: {path}\n@@\n+{line}\n*** End Patch"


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

    def test_detector_patterns_and_test_fixtures_are_not_ui_edits(self) -> None:
        for path in (MODULE_PATH, Path(__file__)):
            patch = MENU_PATCH.replace("components/Nav.tsx", str(path))
            self.assertFalse(motion_review.touches_motion("apply_patch", patch))

    def test_only_motion_in_the_written_code_counts(self) -> None:
        for command in (
            "echo 'transition: all' >> notes.md",
            "cat <<<'transition: opacity' >notes.md",
            "tee notes.md <<<'transition: opacity' >/dev/null",
            "printf 'transition' | tee -a 'my notes.md' >/dev/null",
            "sed -i '' 's/transition/animation/' notes.md",
            "sed -i 's/transition/animation/' notes.md history.txt",
            "printf '%s' 'release notes\ntransition: opacity' >notes.md",
            "rg transition src && echo done > status.ts",
            "cat > notes.md <<'END'\ntransition: all\nEND\ncat > app.ts <<EOF\nok\nEOF",
            "rg transition > results.log",
        ):
            with self.subTest(command=command):
                self.assertFalse(motion_review.touches_motion("exec_command", {"cmd": command}))

    def test_motion_writes_with_quoted_paths_or_multiple_commands(self) -> None:
        for command in (
            'echo "transition: opacity 150ms" > "$dir/my menu.css"',
            r'printf ".button {\ntransition: all;\n}" >menu.css',
            "printf '%s' '.button {\ntransition: opacity 150ms;\n}' >menu.css",
            "sed -i 's/transition: all/transition: none/' menu.css notes.md",
            "tee menu.css <<EOF\ntransition: all\nEOF",
            "cat <<<'.menu { transition: opacity 150ms; }' >menu.css",
            "tee menu.css <<<'transition: opacity' >/dev/null",
            "perl -pi -e 's/transition: all/transition: none/' menu.css",
            "printf 'transition: opacity' | tee -a menu.css >/dev/null",
            "sed -i '' 's/transition: all/transition: opacity/' menu.css",
            "echo test > notes.md && cat <<'CSS' >menu.css\n@keyframes enter {}\nCSS",
            "apply_patch <<'PATCH'\n" + MENU_PATCH + "\nPATCH",
        ):
            with self.subTest(command=command):
                self.assertTrue(motion_review.touches_motion("Bash", {"command": command}))

    def test_multiline_pipelines_keep_content_until_the_command_ends(self) -> None:
        for separator in ("|\n", "|\n # comment\n\n", "| \\\n", "| cat |\n"):
            for path, expected in (("menu.css", True), ("notes.md", False)):
                command = f"printf 'transition: opacity' {separator} tee {path}\necho ok > app.ts"
                with self.subTest(command=command):
                    self.assertEqual(motion_review.shell_touches_motion(command), expected)

    def test_shell_argv_keeps_the_script_separate_from_the_interpreter(self) -> None:
        for path, expected in (("menu.css", True), ("notes.md", False)):
            args = ["/bin/zsh", "-lc", f"echo 'transition: all' >{path}"]
            self.assertEqual(motion_review.touches_motion("shell", {"command": args}), expected)

    def test_editor_expressions_only_count_when_written_to_code(self) -> None:
        for program, flag, script in (
            ("sed", "-i", "'s/transition: all/transition: opacity 150ms/'"),
            ("sed", "-i", "-e 's/title/name/' -e 's/transition/animation/'"),
            ("sed", "-i ''", "-e 's/title/name/' -e's/transition/animation/'"),
            ("sed", "--in-place", "--expression='s/transition/animation/'"),
            ("perl", "-pi", "-e 's/title/name/' -e 's/transition/animation/'"),
        ):
            read = f"{program} {script} menu.css"
            edit = f"{program} {flag} {script}"
            for command, expected in (
                (read, False),
                (f"{read} >notes.md", False),
                (f"{read} | tee notes.md", False),
                (f"{read} >menu.tmp.css && mv menu.tmp.css menu.css", True),
                (f"{read} | tee -a menu.css", True),
                (f"{edit} menu.css notes.md", True),
                (f"{edit} notes.md", False),
            ):
                with self.subTest(command=command):
                    touched = motion_review.touches_motion("exec_command", {"cmd": command})
                    self.assertEqual(touched, expected)

    def test_patch_ignores_prose_and_unchanged_motion_context_per_file(self) -> None:
        patch = (
            "*** Begin Patch\n*** Add File: notes.md\n+transition: all\n"
            "*** Update File: Nav.tsx\n@@\n transition: opacity\n+const title = 'Home'\n"
            "*** End Patch"
        )
        self.assertFalse(motion_review.touches_motion("apply_patch", patch))
        self.assertTrue(
            motion_review.touches_motion(
                "apply_patch", patch.replace(" transition: opacity", "-transition: opacity")
            )
        )

    def test_png_export_scale_is_not_motion(self) -> None:
        self.assertFalse(motion_review.touches_motion("apply_patch", {"command": PNG_EXPORT_PATCH}))
        for line in (
            "await sheet.render({ format: 'png', scale: 3 })",
            'await sheet.render({ "format": "png", scale: .5, range })',
            'await sheet.render({ scale: 2e0, format: "png" })',
        ):
            with self.subTest(line=line):
                patch = added_line_patch("capture.ts", line)
                self.assertFalse(motion_review.touches_motion("apply_patch", patch))

    def test_scale_outside_a_png_export_still_counts(self) -> None:
        for path, line in (
            ("menu.css", ".menu[data-open] { scale: 0.96; }"),
            ("menu.js", "gsap.to(menu, { scale: 1, opacity: 1 })"),
            ("Card.jsx", "<motion.div initial={{ opacity: 0, scale: 0.96 }} />"),
            ("Card.jsx", "card.render({ scale: 0.96 })"),
            ("build.mjs", 'await check.render({ format: "png", scale: zoom })'),
            (
                "build.mjs",
                'const shot = sheet.render({ format: "png", scale: 2 }), pop = { scale: 0.9 };',
            ),
            ("Card.jsx", "menu.render({ label: 'format: \"png\"', scale: 0.96 })"),
            ("Card.jsx", 'menu.render({ format: "png" + suffix, scale: 0.96 })'),
            ("Card.jsx", 'applyFrame({ /* .render({ format: "png", */ scale: 0.96 })'),
            ("Card.jsx", 'menu.render({ format: "png", scale: 0.96 }, onFrame)'),
        ):
            with self.subTest(path=path, line=line):
                patch = added_line_patch(path, line)
                self.assertTrue(motion_review.touches_motion("apply_patch", patch))

    def test_png_export_with_real_motion_in_one_patch_counts(self) -> None:
        patch = PNG_EXPORT_PATCH.replace(
            "*** End Patch",
            "*** Update File: menu.css\n@@\n+.menu { transition: scale 150ms; }\n*** End Patch",
        )
        self.assertTrue(motion_review.touches_motion("apply_patch", {"command": patch}))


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

    def test_tracker_checkpoint_does_not_mark_the_session(self) -> None:
        command = (
            "cat >/tmp/TRACKER.md <<'CHECKPOINT'\n"
            "| Menu | Check the transition and animation | Closed |\n"
            "CHECKPOINT\nhead -12 /tmp/TRACKER.md"
        )
        result = self.run_hook(
            {
                "hook_event_name": "PostToolUse",
                "session_id": "s1",
                "tool_name": "exec_command",
                "tool_input": {"cmd": command},
            }
        )
        self.assertEqual(result, (0, "", ""))
        self.assertFalse(motion_review.state_file("s1").exists())
        self.assertEqual(self.stop("Batch complete."), (0, "", ""))

    def test_png_export_scale_change_leaves_the_session_alone(self) -> None:
        result = self.run_hook(
            {
                "hook_event_name": "PostToolUse",
                "session_id": "s1",
                "tool_name": "apply_patch",
                "tool_input": {"command": PNG_EXPORT_PATCH},
            }
        )
        self.assertEqual(result, (0, "", ""))
        self.assertFalse(motion_review.state_file("s1").exists())
        self.assertEqual(self.stop("Exported the sheet at twice the resolution."), (0, "", ""))

    def test_reminder_does_not_demand_a_disclaimer_on_unrelated_replies(self) -> None:
        self.edit()
        code, _, reason = self.stop("The menu is ready.")
        self.assertEqual(code, 2)
        self.assertNotIn("Otherwise add", reason)
        self.assertEqual(self.stop("Unrelated follow-up."), (0, "", ""))
        self.edit()
        self.assertEqual(self.stop("The menu changed.")[0], 2)

    def test_unreadable_input_never_fails_the_turn(self) -> None:
        with mock.patch("sys.stdin", io.StringIO("not json")):
            self.assertEqual(motion_review.main(), 0)


if __name__ == "__main__":
    unittest.main()
