"""Exercise setup with isolated homes and local CLI doubles, without network or installs."""

import json
import os
import shutil
import subprocess
import tempfile
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

CLI_DOUBLE = """#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
runtime = Path(sys.argv[0]).name
args = sys.argv[1:]
with open(os.environ["SETUP_CALLS"], "a") as log:
    log.write(json.dumps([runtime, *args]) + "\\n")
if runtime in ("sourcekit-lsp", "typescript-language-server"):
    sys.exit(0)
if runtime == "npm":
    assert args == ["install", "--global", "typescript", "typescript-language-server"]
    target = Path(sys.argv[0]).with_name("typescript-language-server")
    target.symlink_to(Path(sys.argv[0]).with_name("sourcekit-lsp"))
    sys.exit(0)
root = Path(os.environ["SETUP_REPOSITORY"])
def selected():
    names = [f"{runtime}-plugins.txt"] + ["codex-project-plugins.txt"] * (runtime == "codex")
    return [line for n in names for line in (root / "config" / n).read_text().splitlines() if line]
if args == ["plugin", "list", "--json"] + ["--disable", "remote_plugin"] * (runtime == "codex"):
    if "SETUP_CODEX_HANGS" in os.environ:
        import time
        time.sleep(30)
    # A project list can turn plugins off, so setup has to ask from outside one.
    assert runtime == "claude" or Path.cwd() == Path("/")
    ids = selected()
    off = set(ids) - set((root / "config" / f"{runtime}-plugins.txt").read_text().splitlines())
    state = Path(os.environ["SETUP_CALLS"]).with_name(runtime + "-added.json")
    added = json.loads(state.read_text()) if state.exists() else []
    ids = [item for item in ids if item != ids[0] or item in added]
    rows = [{("pluginId" if runtime == "codex" else "id"): item,
             "enabled": item not in off, "scope": "user", "version": "1.0.0"}
            for item in [*ids, "external-extra@outside", "mintlify-docs@patrick-tools"]
            if item and not item.startswith("#")]
    print(json.dumps({"installed": rows} if runtime == "codex" else rows))
elif args[:3] == ["plugin", "marketplace", "list"]:
    print("[]" if runtime == "claude" else "")
elif args[:3] == ["plugin", "marketplace", "add"]:
    pass
elif args[:3] in (["plugin", "marketplace", "upgrade"], ["plugin", "marketplace", "update"]):
    assert len(args) == 4, "Bulk marketplace refresh is forbidden"
    expected = {line.rsplit("@", 1)[1] for line in selected()}
    assert args[3] in expected
elif args[:2] == ["plugin", "update"]:
    assert args[2] in selected()
elif args[:2] in (["plugin", "add"], ["plugin", "install"]):
    assert args[2] in selected()
    state = Path(os.environ["SETUP_CALLS"]).with_name(runtime + "-added.json")
    added = json.loads(state.read_text()) if state.exists() else []
    state.write_text(json.dumps([*added, args[2]]))
    if runtime == "claude":
        settings_home = Path(os.environ.get("CLAUDE_CONFIG_DIR", Path.home() / ".claude"))
        settings = settings_home / "settings.json"
        data = json.loads(settings.read_text()) if settings.exists() else {}
        data.setdefault("enabledPlugins", {})[args[2]] = True
        settings.parent.mkdir(parents=True, exist_ok=True)
        settings.write_text(json.dumps(data))
else:
    raise SystemExit("Unexpected or destructive CLI call: " + repr(args))
"""


class SetupTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name)
        self.home = self.base / "home"
        self.home.mkdir()
        self.codex_home = self.base / "custom-codex"
        self.profile = self.base / "custom-claude"
        self.bin = self.base / "bin"
        self.bin.mkdir()
        self.calls = self.base / "calls.jsonl"
        self.env = {
            "LC_ALL": "C",
            "HOME": str(self.home),
            "CODEX_HOME": str(self.codex_home),
            "CLAUDE_CONFIG_DIR": str(self.profile),
            "PATH": str(self.bin),
            "SETUP_CALLS": str(self.calls),
            "SETUP_REPOSITORY": str(ROOT),
        }
        for name in (
            "bash",
            "cat",
            "python3",
            "git",
            "dirname",
            "mkdir",
            "ln",
            "readlink",
            "rm",
            "awk",
        ):
            (self.bin / name).symlink_to(shutil.which(name))
        for name in ("codex", "claude", "npm", "sourcekit-lsp", "typescript-language-server"):
            path = self.bin / name
            path.write_text(CLI_DOUBLE)
            path.chmod(0o755)

    def run_script(self, name, *args, check=True):
        result = subprocess.run(
            ["bash", str(ROOT / "scripts" / name), *args],
            env=self.env,
            capture_output=True,
            text=True,
            check=False,
        )
        if check:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result

    def recorded_calls(self):
        return (
            [json.loads(line) for line in self.calls.read_text().splitlines()]
            if self.calls.exists()
            else []
        )

    def test_codex_setup_preserves_other_owners_and_never_calls_claude(self):
        self.codex_home.mkdir()
        config = self.codex_home / "config.toml"
        config.write_text(
            'model_provider = "local-proxy"\nmodel = "anthropic/example"\n'
            '[model_providers.local-proxy]\nbase_url = "http://127.0.0.1:10100/v1"\n'
            '[mcp_servers.external]\ncommand = "external-tool"\n'
            '[hooks]\npath = "private-hook"\n'
        )
        original = tomllib.loads(config.read_text())
        self.profile.mkdir()
        settings = self.profile / "settings.json"
        settings.write_text('{"untouched": true}\n')
        skills = self.home / ".agents/skills"
        skills.mkdir(parents=True)
        retained = skills / "outside-team"
        retained.symlink_to(self.base / "external-owner")
        retired = skills / "production-hardening"
        retired.symlink_to(ROOT / ".agents/skills/production-hardening")
        cached = self.codex_home / "plugins/cache/outside/kept.txt"
        cached.parent.mkdir(parents=True)
        cached.write_text("preserved")
        ideate = (
            self.codex_home
            / "plugins/cache/openai-curated-remote/product-design/1/skills/ideate/SKILL.md"
        )
        ideate.parent.mkdir(parents=True)
        ideate.write_text("fixture")
        # Setup drops its own link to a removed skill. It keeps unrelated broken links, which the
        # final check reports.
        result = self.run_script("setup-new-machine.sh", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Skill links point at nothing", result.stderr)
        after = tomllib.loads(config.read_text())
        for key in ("model_provider", "model", "model_providers"):
            self.assertEqual(after[key], original[key])
        # Setup adds only its managed push scope hook and keeps other hook settings.
        self.assertEqual(after["hooks"]["path"], original["hooks"]["path"])
        self.assertEqual(
            [entry["hooks"][0]["statusMessage"] for entry in after["hooks"]["PreToolUse"]],
            ["Checking agent push scope", "Checking for a heavy job"],
        )
        self.assertEqual(after["mcp_servers"]["external"], original["mcp_servers"]["external"])
        self.assertIn(str(ideate.resolve()), [item["path"] for item in after["skills"]["config"]])
        self.assertEqual(settings.read_text(), '{"untouched": true}\n')
        self.assertEqual(list(self.profile.iterdir()), [settings])
        self.assertEqual(retained.readlink(), self.base / "external-owner")
        self.assertFalse(retired.is_symlink())
        self.assertEqual(cached.read_text(), "preserved")
        self.assertFalse((self.home / ".codex").exists())
        self.assertEqual({call[0] for call in self.recorded_calls()}, {"codex"})
        first = config.read_bytes()
        self.run_script("bootstrap.sh")
        self.assertEqual(config.read_bytes(), first)

    def test_cloud_setup_links_instructions_mini_ssh_and_everyday_skills(self):
        for name in ("codex", "claude", "npm", "sourcekit-lsp", "typescript-language-server"):
            (self.bin / name).write_text("#!/bin/sh\nexit 97\n")
        result = self.run_script("bootstrap.sh", "--cloud")
        helper = self.home / ".local/bin/mini-ssh"
        self.assertEqual(helper.readlink(), ROOT / "scripts/mini_ssh.py")
        self.assertTrue(helper.stat().st_mode & 0o111)
        self.assertEqual((self.codex_home / "AGENTS.md").readlink(), ROOT / "global/AGENTS.md")
        self.assertEqual((self.codex_home / "reference").readlink(), ROOT / "global/reference")
        everyday = {
            line
            for line in (ROOT / "config/cloud-skills.txt").read_text().splitlines()
            if line and not line.startswith("#")
        }
        skills = self.home / ".agents/skills"
        self.assertIn("feature-delivery", everyday)
        self.assertIn("plan-linear-work", everyday)
        self.assertEqual({path.name for path in skills.iterdir()}, everyday)
        self.assertTrue(all((path / "SKILL.md").is_file() for path in skills.iterdir()))
        self.assertIn(f"{len(everyday)} skills", result.stdout)
        # The environment owns settings, hooks and MCP servers.
        self.assertFalse((self.codex_home / "config.toml").exists())
        self.assertFalse((self.home / ".agents/xcode-skills").exists())
        self.assertFalse(self.profile.exists())
        self.assertEqual(self.recorded_calls(), [])
        self.run_script("bootstrap.sh", "--cloud", "--add-only")
        self.assertEqual(helper.readlink(), ROOT / "scripts/mini_ssh.py")

    def test_cloud_setup_preserves_existing_mini_ssh(self):
        helper = self.home / ".local/bin/mini-ssh"
        helper.parent.mkdir(parents=True)
        helper.write_text("keep")
        result = self.run_script("bootstrap.sh", "--cloud", "--add-only", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(str(helper), result.stderr)
        self.assertEqual(helper.read_text(), "keep")

    def test_cloud_setup_preserves_settings_and_drops_unlisted_links(self):
        self.codex_home.mkdir()
        settings = {
            "config.toml": '[mcp_servers.environment]\ncommand = "keep"\n',
            "hooks.json": '{"hooks": {"Stop": []}}\n',
        }
        for name, content in settings.items():
            (self.codex_home / name).write_text(content)
        skills = self.home / ".agents/skills"
        skills.mkdir(parents=True)
        stale = skills / "shadcn"
        stale.symlink_to(ROOT / ".agents/skills/shadcn")
        other = skills / "swiftui-pro"
        other.mkdir()
        self.run_script("bootstrap.sh", "--cloud")
        self.assertFalse(stale.is_symlink())
        self.assertTrue(other.is_dir())
        for name, content in settings.items():
            self.assertEqual((self.codex_home / name).read_text(), content)

    def test_cloud_setup_links_skill_folders_from_other_checkouts(self):
        extra = self.home / "other repo/skills/house-rules"
        extra.mkdir(parents=True)
        (extra / "SKILL.md").write_text("---\nname: house-rules\n---\n")
        self.run_script("bootstrap.sh", "--cloud", str(extra))
        self.run_script("bootstrap.sh", "--cloud", str(extra))
        link = self.home / ".agents/skills/house-rules"
        self.assertEqual(link.resolve(), extra.resolve())
        missing = self.run_script("bootstrap.sh", "--cloud", str(extra.parent), check=False)
        self.assertNotEqual(missing.returncode, 0)
        self.assertIn("Not a skill folder", missing.stderr)

    def test_cloud_setup_keeps_an_existing_instruction_file(self):
        self.codex_home.mkdir()
        existing = self.codex_home / "AGENTS.md"
        existing.write_text("environment rules")
        result = self.run_script("bootstrap.sh", "--cloud", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(existing.read_text(), "environment rules")

    def test_fresh_codex_setup_does_not_create_claude_profile(self):
        # Poison the optional commands: default setup must not even probe their CLIs.
        for name in ("claude", "npm", "sourcekit-lsp", "typescript-language-server"):
            (self.bin / name).write_text("#!/bin/sh\nexit 97\n")
        self.run_script("setup-new-machine.sh")
        self.assertFalse(self.profile.exists())
        self.assertFalse((self.home / ".claude").exists())
        self.assertTrue((self.home / ".agents/skills/feature-delivery").is_symlink())

    def test_codex_setup_pins_npx_and_verifies_the_pinned_server(self):
        # The desktop app starts MCP servers without nvm on PATH, so setup pins npx's absolute
        # path, and the verifier must accept that pin instead of reporting drift.
        node_bin = self.base / "node/bin"
        node_bin.mkdir(parents=True)
        npx = node_bin / "npx"
        npx.write_text("#!/bin/sh\n")
        npx.chmod(0o755)
        self.env["PATH"] = f"{self.bin}:{node_bin}"

        self.run_script("setup-new-machine.sh")

        config = tomllib.loads((self.codex_home / "config.toml").read_text())
        server = config["mcp_servers"]["mobilebuildmcp"]
        self.assertEqual(server["command"], str(npx))
        self.assertTrue(server["env"]["PATH"].startswith(f"{node_bin}:"))

    def test_check_accepts_a_working_pin_the_shell_would_not_pick(self):
        for folder in ("one/bin", "two/bin"):
            npx = self.base / folder / "npx"
            npx.parent.mkdir(parents=True)
            npx.write_text("#!/bin/sh\n")
            npx.chmod(0o755)
        self.env["PATH"] = f"{self.bin}:{self.base / 'one/bin'}"
        self.run_script("setup-new-machine.sh")
        self.env["PATH"] = f"{self.bin}:{self.base / 'two/bin'}"
        self.assertIn(
            "PASS Managed Codex MCP servers", self.run_script("verify-setup.sh", check=False).stdout
        )

        config = self.codex_home / "config.toml"
        config.write_text(config.read_text().replace("mobilebuildmcp@", "mobilebuildmcp@0."))
        self.assertIn("MCP servers drifted", self.run_script("verify-setup.sh", check=False).stderr)

    def test_check_names_a_plugin_list_that_hangs(self):
        self.run_script("setup-new-machine.sh")
        self.env |= {"SETUP_CODEX_HANGS": "1", "CODEX_PLUGINS_SECONDS": "0.5"}
        result = self.run_script("verify-setup.sh", check=False)
        self.assertEqual(result.returncode, 1)
        self.assertIn("No answer after 0.5 seconds from: codex plugin list", result.stderr)
        self.assertIn("FAIL Codex couldn't list its plugins", result.stderr)
        self.assertNotIn("FAIL Codex plugin", result.stderr)

    def test_default_configuration_locations(self):
        self.env.pop("CODEX_HOME")
        self.env.pop("CLAUDE_CONFIG_DIR")
        self.run_script("setup-new-machine.sh")
        self.assertTrue((self.home / ".codex/AGENTS.md").is_symlink())
        self.assertFalse((self.home / ".claude").exists())
        self.run_script("setup-new-machine.sh", "--claude")
        self.assertTrue((self.home / ".claude/CLAUDE.md").is_symlink())
        self.assertTrue((self.home / ".claude/skills/feature-delivery").is_symlink())

    def test_missing_harness_fails_before_configuration(self):
        for runtime in ("codex", "claude"):
            (self.bin / runtime).unlink()
        for options in ((), ("--claude",)):
            result = self.run_script("setup-new-machine.sh", *options, check=False)
            self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.profile.exists())
        self.assertFalse(self.codex_home.exists())
        self.assertEqual(list(self.home.iterdir()), [])

    def test_optional_claude_setup_preserves_codex_and_extra_plugins(self):
        self.codex_home.mkdir()
        config = self.codex_home / "config.toml"
        config.write_text("# provider-owned contents\n")
        self.profile.mkdir()
        settings = self.profile / "settings.json"
        settings.write_text(
            json.dumps(
                {
                    "enabledPlugins": {"external-extra@outside": True},
                    "hooks": {"Stop": [{"hooks": [{"command": "private-hook"}]}]},
                }
            )
        )
        (self.bin / "codex").write_text("#!/bin/sh\nexit 97\n")
        (self.bin / "typescript-language-server").unlink()
        self.run_script("setup-new-machine.sh", "--claude")
        self.assertEqual(config.read_text(), "# provider-owned contents\n")
        after = json.loads(settings.read_text())
        self.assertTrue(after["enabledPlugins"]["external-extra@outside"])
        self.assertEqual(after["hooks"]["Stop"][0]["hooks"][0]["command"], "private-hook")
        self.assertEqual((self.profile / "CLAUDE.md").readlink(), ROOT / "global/AGENTS.md")
        self.assertTrue((self.profile / "skills/feature-delivery").is_symlink())
        self.assertFalse((self.home / ".claude").exists())
        self.assertFalse((self.home / ".agents").exists())
        calls = self.recorded_calls()
        self.assertEqual({call[0] for call in calls}, {"claude", "npm"})
        self.assertEqual(sum(call[0] == "npm" for call in calls), 1)
        self.assertFalse(
            any(any(arg in ("remove", "uninstall", "disable") for arg in call) for call in calls)
        )

    def test_refresh_preserves_unselected_plugins_and_other_harness(self):
        self.codex_home.mkdir()
        config = self.codex_home / "config.toml"
        config.write_text(
            'model_provider = "outside"\n[model_providers.outside]\nbase_url = "local"\n'
        )
        self.run_script("refresh-codex-plugins.sh")
        parsed = tomllib.loads(config.read_text())
        self.assertEqual(parsed["model_provider"], "outside")
        self.assertFalse(self.profile.exists())
        self.assertEqual({call[0] for call in self.recorded_calls()}, {"codex"})
        checked = json.loads((self.codex_home / "local/marketplace-checks.json").read_text())
        self.assertEqual(
            set(checked),
            {"cloudflare", "firebase", "mintlify-marketplace", "claude-plugins-official"},
        )
        codex_calls = self.recorded_calls()
        before = config.read_bytes()
        self.run_script("refresh-claude-plugins.sh")
        self.assertEqual(config.read_bytes(), before)
        claude_calls = self.recorded_calls()[len(codex_calls) :]
        self.assertEqual({call[0] for call in claude_calls}, {"claude"})
        for runtime, calls in (("codex", codex_calls), ("claude", claude_calls)):
            selected = set((ROOT / f"config/{runtime}-plugins.txt").read_text().splitlines())
            if runtime == "codex":
                extra = ROOT / "config/codex-project-plugins.txt"
                selected |= set(extra.read_text().splitlines())
            refreshed = {
                call[3]
                for call in calls
                if call[1:3] in (["plugin", "update"], ["plugin", "add"], ["plugin", "install"])
            }
            self.assertEqual(refreshed, selected)
            self.assertFalse(
                any("remove" in call or "disable" in call or "uninstall" in call for call in calls)
            )

    def test_refresh_reports_official_superpowers_conflict_without_changing_settings(self):
        self.profile.mkdir()
        settings = self.profile / "settings.json"
        settings.write_text('{"enabledPlugins":{"superpowers@claude-plugins-official":true}}')
        before = settings.read_bytes()
        result = self.run_script("refresh-claude-plugins.sh", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Existing settings were preserved", result.stderr)
        self.assertEqual(settings.read_bytes(), before)
        self.assertEqual(self.recorded_calls(), [])
        self.assertFalse(
            any("disable" in call or "uninstall" in call for call in self.recorded_calls())
        )

    def test_setup_leaves_grouped_skills_to_their_plugin(self):
        """A private script installs some skills as plugin groups and links each source."""
        self.run_script("setup-new-machine.sh")
        link = self.home / ".agents/skills/feature-delivery"
        self.assertTrue(link.is_symlink())
        groups = self.codex_home / "local/skill-groups"
        (groups / "sources").mkdir(parents=True)
        source = ROOT / ".agents/skills/feature-delivery"
        (groups / "sources/feature-delivery").symlink_to(source)
        applied = self.base / "applied"
        script = self.base / "groups.py"
        script.write_text(f"import sys\nopen({str(applied)!r}, 'a').write(sys.argv[1] + ' ')\n")
        (groups / "installed.json").write_text(json.dumps({"script": str(script)}))

        self.run_script("bootstrap.sh")
        self.assertFalse(link.is_symlink())
        self.assertTrue((self.home / ".agents/skills/feature-spike").is_symlink())
        commit = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True)
        recorded = (self.codex_home / "local/device-setup").read_text().splitlines()
        self.assertEqual(recorded[0], commit.strip())
        self.assertTrue(os.access(recorded[1], os.X_OK))
        result = self.run_script("verify-setup.sh")
        self.assertIn("feature-delivery loads from a skill group", result.stdout)
        self.assertEqual(applied.read_text(), "apply check ")

        link.symlink_to(source)
        result = self.run_script("verify-setup.sh", check=False)
        self.assertIn("feature-delivery loads twice", result.stderr)

    def test_claude_check_ignores_broken_codex_links(self):
        self.run_script("setup-new-machine.sh", "--claude")
        broken = self.codex_home / "skills/gone"
        broken.parent.mkdir(parents=True, exist_ok=True)
        broken.symlink_to(self.base / "missing")
        self.run_script("verify-setup.sh", "--claude")

    def test_conflicting_selected_link_is_preserved(self):
        skills = self.home / ".agents/skills"
        skills.mkdir(parents=True)
        name = next(
            path.name
            for path in (ROOT / ".agents/skills").iterdir()
            if (path / "SKILL.md").is_file()
        )
        target = skills / name
        target.mkdir()
        (target / "SKILL.md").write_text("local work")
        result = self.run_script("bootstrap.sh", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Refusing to replace", result.stderr)
        self.assertEqual((target / "SKILL.md").read_text(), "local work")

    def test_invalid_options_fail_before_writes_or_commands(self):
        for script in ("bootstrap.sh", "setup-new-machine.sh", "verify-setup.sh"):
            result = self.run_script(script, "--unknown", check=False)
            self.assertEqual(result.returncode, 2)
        self.assertEqual(list(self.home.iterdir()), [])
        self.assertFalse(self.calls.exists())
        self.assertFalse(self.profile.exists())
        self.assertFalse(self.codex_home.exists())


if __name__ == "__main__":
    unittest.main()
