from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import generate_catalog


class SnapshotRefreshTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.data = root / "runtime-data.local.json"
        self.status = root / "runtime-refresh.local.json"
        self.previous = json.dumps(
            {
                "generatedAt": "2026-01-01T00:00:00Z",
                "items": [{"name": "original", "type": "plugin", "runtimes": ["codex", "claude"]}],
            }
        )
        self.data.write_text(self.previous)
        self.enterContext(mock.patch.dict(os.environ, {}, clear=True))
        self.enterContext(mock.patch.object(Path, "home", return_value=root))
        self.enterContext(mock.patch.object(generate_catalog, "RUNTIME_DATA", self.data))
        self.enterContext(mock.patch.object(generate_catalog, "ROOT", root))
        self.enterContext(
            mock.patch.object(generate_catalog, "build_catalog", return_value={"items": []})
        )
        self.enterContext(mock.patch.object(generate_catalog, "write_or_check_catalog"))
        self.enterContext(mock.patch("sys.argv", ["catalog", "--snapshot-runtime"]))
        self.enterContext(mock.patch("builtins.print"))
        self.command = generate_catalog.run_json_command
        self.run = self.enterContext(mock.patch.object(generate_catalog, "run_json_command"))
        self.good = {"installed": [{"pluginId": "demo@example", "name": "demo", "enabled": True}]}

    def test_failed_empty_or_partial_provider_never_overwrites_last_success(self):
        for response in (
            subprocess.TimeoutExpired("private-command", 10),
            subprocess.CalledProcessError(1, "private-command"),
            FileNotFoundError(),
            {},
            {"installed": []},
            {"installed": [{}]},
            {"installed": "private"},
        ):
            with self.subTest(response=response):
                self.run.side_effect = [response]
                with self.assertRaisesRegex(SystemExit, "Codex plugins") as exc:
                    generate_catalog.main()
                self.assertEqual(self.data.read_text(), self.previous)
                self.assertIn("Codex plugins", json.loads(self.status.read_text())["providers"])
                self.assertNotIn("private", str(exc.exception) + self.status.read_text())

    def test_interruption_and_recovery(self):
        self.run.side_effect = [KeyboardInterrupt(), self.good]
        with self.assertRaises(KeyboardInterrupt):
            generate_catalog.main()
        self.assertEqual(self.data.read_text(), self.previous)
        self.assertEqual(json.loads(self.status.read_text())["providers"], ["Codex plugins"])
        generate_catalog.main()
        self.assertFalse(self.status.exists())
        result = json.loads(self.data.read_text())
        self.assertEqual(result["items"][0]["name"], "demo")
        self.assertEqual(result["providers"]["Codex plugins"]["count"], 1)
        self.assertGreaterEqual(result["providers"]["Codex plugins"]["seconds"], 0)
        self.assertEqual(self.data.stat().st_mode & 0o777, 0o600)

    def test_failure_on_optional_provider_keeps_complete_snapshot_and_retry_scope(self):
        self.run.side_effect = [self.good, []]
        with (
            mock.patch("sys.argv", ["catalog", "--snapshot-runtime", "--include-claude"]),
            self.assertRaisesRegex(SystemExit, "Claude plugins"),
        ):
            generate_catalog.main()
        self.assertEqual(self.data.read_text(), self.previous)
        status = json.loads(self.status.read_text())
        self.assertEqual(status["providers"], ["Claude plugins"])
        self.assertTrue(status["includeClaude"])

    def test_no_previous_result_does_not_publish_empty_success(self):
        self.data.unlink()
        self.run.return_value = {"installed": []}
        with self.assertRaises(SystemExit):
            generate_catalog.main()
        self.assertFalse(self.data.exists())
        self.assertTrue(self.status.exists())

    def test_skill_only_installation_can_report_a_legitimately_empty_plugin_list(self):
        self.data.unlink()
        self.run.return_value = {"installed": []}
        skills = [{"name": "example", "type": "skill"}]
        with mock.patch.object(generate_catalog, "user_skill_items", return_value=skills):
            generate_catalog.main()
            generate_catalog.main()
        self.assertEqual(json.loads(self.data.read_text())["items"], skills)
        self.assertFalse(self.status.exists())

    def test_missing_installed_key_is_never_an_empty_list(self):
        self.data.unlink()
        self.run.return_value = {}
        with (
            mock.patch.object(
                generate_catalog,
                "user_skill_items",
                return_value=[{"name": "example", "type": "skill"}],
            ),
            self.assertRaisesRegex(SystemExit, "Codex plugins"),
        ):
            generate_catalog.main()
        self.assertFalse(self.data.exists())

    def test_confirming_removal_only_accepts_a_valid_empty_response(self):
        self.run.side_effect = [{}, {"installed": []}]
        with (
            mock.patch(
                "sys.argv", ["catalog", "--snapshot-runtime", "--confirm-empty-plugins", "codex"]
            ),
            mock.patch.object(
                generate_catalog,
                "user_skill_items",
                return_value=[{"name": "example", "type": "skill"}],
            ),
        ):
            with self.assertRaisesRegex(SystemExit, "Codex plugins"):
                generate_catalog.main()
            self.assertEqual(self.data.read_text(), self.previous)
            generate_catalog.main()
        self.assertEqual(
            json.loads(self.data.read_text())["providers"]["Codex plugins"]["count"], 0
        )

    def test_requested_empty_project_scan_cannot_replace_the_last_inventory(self):
        self.run.return_value = self.good
        with (
            mock.patch(
                "sys.argv", ["catalog", "--snapshot-runtime", "--repos-root", str(self.data.parent)]
            ),
            self.assertRaisesRegex(SystemExit, "Project skills"),
        ):
            generate_catalog.main()
        self.assertEqual(self.data.read_text(), self.previous)
        status = json.loads(self.status.read_text())
        self.assertEqual(status["providers"], ["Project skills"])
        self.assertTrue(status["includeProjects"])
        self.assertNotIn(str(self.data.parent), self.status.read_text())

    def test_interrupted_replace_preserves_snapshot_and_removes_temp_file(self):
        self.run.return_value = self.good
        replace = os.replace

        def fail_snapshot(source, dest):
            if Path(dest) == self.data:
                raise OSError("write failed")
            replace(source, dest)

        with mock.patch("os.replace", side_effect=fail_snapshot), self.assertRaises(SystemExit):
            generate_catalog.main()
        self.assertEqual(self.data.read_text(), self.previous)
        self.assertEqual(set(self.data.parent.iterdir()), {self.status, self.data})

    def test_plugin_discovery_timeout_is_finite_and_allows_slow_success(self):
        with mock.patch("subprocess.run") as run:
            run.return_value.stdout = json.dumps(self.good)
            self.command(["codex", "plugin", "list", "--json"])
            self.assertEqual(run.call_args.kwargs["timeout"], 240)
            self.command(["claude", "plugin", "list", "--json"])
            self.assertEqual(run.call_args.kwargs["timeout"], 20)


class CatalogGenerationTests(unittest.TestCase):
    def test_catalog_contains_canonical_skills_and_plugins(self) -> None:
        catalog = generate_catalog.build_catalog()
        items = catalog["items"]

        self.assertEqual(len([item for item in items if item["type"] == "skill"]), 45)
        self.assertEqual(len([item for item in items if item["type"] == "plugin"]), 23)
        self.assertEqual(len({item["id"] for item in items}), len(items))
        self.assertEqual({item["availability"] for item in items}, {"Global"})
        self.assertEqual(catalog["schemaVersion"], 6)
        self.assertEqual(
            next(item for item in items if item["name"] == "mobilebuildmcp")["displayName"],
            "MobileBuildMCP",
        )

    def test_custom_invocation_policy_is_visible(self) -> None:
        items = generate_catalog.build_catalog()["items"]
        managed = {
            item["name"]: item["invocation"]
            for item in items
            if item["type"] == "skill" and item["sourceLabel"] == "Pat Dugan"
        }

        self.assertEqual(managed["feature-delivery"], "Automatic")
        self.assertEqual(managed["bootstrap-repository"], "Automatic")
        self.assertEqual(
            set(managed),
            {
                "align-ui-to-design-system",
                "analyze-ui-video",
                "audit-design-system-health",
                "bootstrap-repository",
                "code-native-ui-ideation",
                "compare-ui-pixels",
                "feature-delivery",
                "feature-spike",
                "generate-mintlify-reference",
                "hunt-bug-classes",
                "integrate-app-intents",
                "review-mintlify-docs",
                "run-remote-dev-server",
                "scaffold-mintlify-site",
                "tune-mobile-client-performance",
                "write-mintlify-changelog",
            },
        )
        self.assertTrue(
            all(
                item["path"].startswith(".agents/skills/")
                and item["sourceUrl"].startswith("https://github.com/pdugan20/skills/blob/v3.8.2/")
                for item in items
                if item["type"] == "skill" and item["name"] in managed
            )
        )

    def test_skills_expose_repository_directory_and_owner_identity(self) -> None:
        items = generate_catalog.build_catalog()["items"]
        feature_delivery = next(item for item in items if item["id"] == "skill:feature-delivery")

        self.assertEqual(
            feature_delivery["repositoryUrl"],
            "https://github.com/pdugan20/skills",
        )
        self.assertEqual(
            feature_delivery["skillsShUrl"],
            "https://skills.sh/pdugan20/skills/feature-delivery",
        )
        self.assertEqual(
            feature_delivery["ownerAvatarUrl"],
            "https://github.com/pdugan20.png?size=96",
        )
        self.assertIsNone(feature_delivery["brand"])

    def test_official_plugins_use_product_identity(self) -> None:
        items = generate_catalog.build_catalog()["items"]
        anthropic = next(item for item in items if item["name"] == "claude-code-setup")
        openai = next(item for item in items if item["name"] == "data-analytics")

        self.assertEqual(anthropic["brand"], "claudecode")
        self.assertEqual(
            anthropic["repositoryUrl"],
            "https://github.com/anthropics/claude-plugins-official",
        )
        self.assertEqual(openai["brand"], "openai")
        self.assertIsNone(openai["repositoryUrl"])

    def test_upstream_skills_keep_their_provenance(self) -> None:
        items = generate_catalog.build_catalog()["items"]
        upstream = {
            item["name"]: (
                item["sourceLabel"],
                item["path"],
                # Verified commits change with each skill update. Their own tests cover them.
                item["sourceUrl"].replace(item["verifiedCommit"] or "main", "main"),
            )
            for item in items
            if item["type"] == "skill" and item["source"] == "third-party"
        }

        self.assertEqual(
            upstream,
            {
                "shadcn": (
                    "shadcn/ui",
                    ".agents/skills/shadcn/SKILL.md",
                    "https://github.com/shadcn-ui/ui/blob/4233ed1caded8c38f4bc14b14afe1f93ebcaf966/skills/shadcn/SKILL.md",
                ),
                "accessibility": (
                    "Addy Osmani",
                    ".agents/skills/accessibility/SKILL.md",
                    "https://github.com/addyosmani/web-quality-skills/blob/main/skills/accessibility/SKILL.md",
                ),
                "vercel-composition-patterns": (
                    "Vercel Labs",
                    ".agents/skills/vercel-composition-patterns/SKILL.md",
                    "https://github.com/vercel-labs/agent-skills/blob/063bee94c3f4df8453406c830b0a7df0f2860278/skills/composition-patterns/SKILL.md",
                ),
                "playwright-best-practices": (
                    "Currents",
                    ".agents/skills/playwright-best-practices/SKILL.md",
                    "https://github.com/currents-dev/playwright-best-practices-skill/blob/main/playwright-best-practices/SKILL.md",
                ),
                "vercel-react-best-practices": (
                    "Vercel Labs",
                    ".agents/skills/vercel-react-best-practices/SKILL.md",
                    "https://github.com/vercel-labs/agent-skills/blob/063bee94c3f4df8453406c830b0a7df0f2860278/skills/react-best-practices/SKILL.md",
                ),
                "animate": (
                    "Emil Kowalski",
                    ".agents/skills/animate/SKILL.md",
                    "https://github.com/emilkowalski/skills/blob/main/skills/animate/SKILL.md",
                ),
                "animate-expo": (
                    "Emil Kowalski",
                    ".agents/skills/animate-expo/SKILL.md",
                    "https://github.com/emilkowalski/skills/blob/main/skills/animate-expo/SKILL.md",
                ),
                "animation-vocabulary": (
                    "Emil Kowalski",
                    ".agents/skills/animation-vocabulary/SKILL.md",
                    "https://github.com/emilkowalski/skills/blob/main/skills/animation-vocabulary/SKILL.md",
                ),
                "animation-performance": (
                    "Emil Kowalski",
                    ".agents/skills/animation-performance/SKILL.md",
                    "https://github.com/emilkowalski/skills/blob/main/skills/animation-performance/SKILL.md",
                ),
                "apple-design": (
                    "Emil Kowalski",
                    ".agents/skills/apple-design/SKILL.md",
                    "https://github.com/emilkowalski/skills/blob/main/skills/apple-design/SKILL.md",
                ),
                "emil-design-eng": (
                    "Emil Kowalski",
                    ".agents/skills/emil-design-eng/SKILL.md",
                    "https://github.com/emilkowalski/skills/blob/main/skills/emil-design-eng/SKILL.md",
                ),
                "find-animation-opportunities": (
                    "Emil Kowalski",
                    ".agents/skills/find-animation-opportunities/SKILL.md",
                    "https://github.com/emilkowalski/skills/blob/main/skills/find-animation-opportunities/SKILL.md",
                ),
                "improve-animations": (
                    "Emil Kowalski",
                    ".agents/skills/improve-animations/SKILL.md",
                    "https://github.com/emilkowalski/skills/blob/main/skills/improve-animations/SKILL.md",
                ),
                "pick-ui-library": (
                    "Emil Kowalski",
                    ".agents/skills/pick-ui-library/SKILL.md",
                    "https://github.com/emilkowalski/skills/blob/main/skills/pick-ui-library/SKILL.md",
                ),
                "review-animations": (
                    "Emil Kowalski",
                    ".agents/skills/review-animations/SKILL.md",
                    "https://github.com/emilkowalski/skills/blob/main/skills/review-animations/SKILL.md",
                ),
                "break-ui": (
                    "Emil Kowalski",
                    ".agents/skills/break-ui/SKILL.md",
                    "https://github.com/emilkowalski/skills/blob/main/skills/break-ui/SKILL.md",
                ),
                "choreograph": (
                    "Emil Kowalski",
                    ".agents/skills/choreograph/SKILL.md",
                    "https://github.com/emilkowalski/skills/blob/main/skills/choreograph/SKILL.md",
                ),
                "gestures": (
                    "Emil Kowalski",
                    ".agents/skills/gestures/SKILL.md",
                    "https://github.com/emilkowalski/skills/blob/main/skills/gestures/SKILL.md",
                ),
                "learn-taste": (
                    "Emil Kowalski",
                    ".agents/skills/learn-taste/SKILL.md",
                    "https://github.com/emilkowalski/skills/blob/main/skills/learn-taste/SKILL.md",
                ),
                "mobile-native": (
                    "Emil Kowalski",
                    ".agents/skills/mobile-native/SKILL.md",
                    "https://github.com/emilkowalski/skills/blob/main/skills/mobile-native/SKILL.md",
                ),
                "remove-animations": (
                    "Emil Kowalski",
                    ".agents/skills/remove-animations/SKILL.md",
                    "https://github.com/emilkowalski/skills/blob/main/skills/remove-animations/SKILL.md",
                ),
                "ui-research": (
                    "Emil Kowalski",
                    ".agents/skills/ui-research/SKILL.md",
                    "https://github.com/emilkowalski/skills/blob/main/skills/ui-research/SKILL.md",
                ),
                "ast-grep": (
                    "ast-grep",
                    ".agents/skills/ast-grep/SKILL.md",
                    "https://github.com/ast-grep/agent-skill/blob/"
                    "0613dc7f82bbfb3b557380b54726b92f73358460/ast-grep/skills/ast-grep/SKILL.md",
                ),
                "technical-writer": (
                    "OneWave AI",
                    ".agents/skills/technical-writer/SKILL.md",
                    "https://github.com/onewave-ai/claude-skills/blob/"
                    "b2267d9171af4f56848d82992381b20b89b44056/technical-writer/SKILL.md",
                ),
                "stageshow": (
                    "Benji Taylor",
                    ".agents/skills/stageshow/SKILL.md",
                    "https://github.com/benjitaylor/skills/blob/"
                    "299140fafd08df55a9c234e610c3f64af3f45531/stageshow/SKILL.md",
                ),
                "find-skills": (
                    "Vercel Labs",
                    ".agents/skills/find-skills/SKILL.md",
                    "https://github.com/vercel-labs/skills/blob/d6b37f62ae23c3825b0ed16c73e123eee0a41fdc/skills/find-skills/SKILL.md",
                ),
                "swiftui-pro": (
                    "Paul Hudson",
                    ".agents/skills/swiftui-pro/SKILL.md",
                    "https://github.com/twostraws/swiftui-agent-skill/blob/"
                    "f2920b63995263f57b3e198674e89a602efba6d2/swiftui-pro/SKILL.md",
                ),
                "ios-accessibility": (
                    "Daniel Devesa Derksen-Staats",
                    ".agents/skills/ios-accessibility/SKILL.md",
                    "https://github.com/dadederk/ios-accessibility-agent-skill/blob/main/ios-accessibility/SKILL.md",
                ),
                "mobilebuildmcp": (
                    "Sentry",
                    ".agents/skills/mobilebuildmcp/SKILL.md",
                    "https://github.com/getsentry/MobileBuildMCP/blob/v2.7.1/skills/mobilebuildmcp/SKILL.md",
                ),
            },
        )

    def test_mintlify_docs_are_personal_skills(self) -> None:
        items = generate_catalog.build_catalog()["items"]
        plugin_ids = {
            plugin_id
            for item in items
            if item["type"] == "plugin"
            for plugin_id in item.get("pluginIds", [])
        }
        personal_skills = {
            item["name"]
            for item in items
            if item["type"] == "skill" and item["sourceLabel"] == "Pat Dugan"
        }

        self.assertNotIn("mintlify-docs@patrick-plugins", plugin_ids)
        self.assertTrue(
            {
                "generate-mintlify-reference",
                "review-mintlify-docs",
                "scaffold-mintlify-site",
                "write-mintlify-changelog",
            }
            <= personal_skills
        )
        self.assertIn("mintlify@mintlify-marketplace", plugin_ids)
        mintlify_plugin = next(
            item for item in items if "mintlify@mintlify-marketplace" in item.get("pluginIds", [])
        )
        self.assertEqual(mintlify_plugin["displayName"], "Mintlify Official Plugin")
        self.assertEqual(mintlify_plugin["sourceLabel"], "Mintlify")

    def test_runtime_owned_plugins_have_a_human_source_label(self) -> None:
        metadata: dict[str, object] = {}

        self.assertEqual(
            generate_catalog.source_details("browser@openai-bundled", metadata),
            ("openai", "Built into Codex"),
        )
        self.assertEqual(
            generate_catalog.source_details("pdf@openai-primary-runtime", metadata),
            ("openai", "Built into Codex"),
        )
        self.assertIn(
            "codex-app-tools@openai-bundled",
            generate_catalog.HIDDEN_RUNTIME_PLUGIN_IDS,
        )

    def test_runtime_snapshot_hides_plumbing_and_disabled_tombstones(self) -> None:
        self.assertFalse(
            generate_catalog.include_runtime_plugin(
                "codex-app-tools@openai-bundled",
                enabled=True,
                desired=None,
            )
        )
        self.assertFalse(
            generate_catalog.include_runtime_plugin(
                "mintlify@claude-plugins-official",
                enabled=False,
                desired=None,
            )
        )
        self.assertFalse(
            generate_catalog.include_runtime_plugin(
                "browser@openai-bundled",
                enabled=True,
                desired=None,
            )
        )
        self.assertFalse(
            generate_catalog.include_runtime_plugin(
                "documents@openai-primary-runtime",
                enabled=True,
                desired=None,
            )
        )
        self.assertTrue(
            generate_catalog.include_runtime_plugin(
                "expected@example",
                enabled=False,
                desired={"id": "plugin:expected"},
            )
        )
        self.assertTrue(
            generate_catalog.include_runtime_plugin(
                "unexpected@example",
                enabled=True,
                desired=None,
            )
        )

    def test_codex_managed_plugins_are_separate_from_cli_plugins(self) -> None:
        items = generate_catalog.build_catalog()["items"]
        managed = {
            installation["pluginId"]
            for item in items
            if item["type"] == "plugin"
            for installation in item["installations"]
            if installation["delivery"] == "managed"
        }

        self.assertEqual(
            managed,
            {
                "data-analytics@openai-curated-remote",
                "figma@openai-curated-remote",
                "github@openai-curated-remote",
                "openai-developers@openai-curated-remote",
                "product-design@openai-curated-remote",
                "slack@openai-curated-remote",
                "vercel@openai-curated-remote",
            },
        )
        self.assertTrue(
            all(
                installation["runtime"] == "codex" and installation["delivery"] == "managed"
                for item in items
                if item["type"] == "plugin"
                for installation in item["installations"]
                if installation["pluginId"] in managed
            )
        )

    def test_agent_specific_plugin_ids_merge_into_logical_capabilities(self) -> None:
        plugins = {
            item["name"]: item
            for item in generate_catalog.build_catalog()["items"]
            if item["type"] == "plugin"
        }

        for name in ("cloudflare", "figma", "firebase", "github", "vercel"):
            self.assertEqual(plugins[name]["runtimes"], ["codex", "claude"])
            self.assertEqual(len(plugins[name]["installations"]), 2)
        self.assertEqual(
            {item["pluginId"] for item in plugins["figma"]["installations"]},
            {
                "figma@openai-curated-remote",
                "figma@claude-plugins-official",
            },
        )

    def test_project_snapshot_discovers_shared_repository_skills(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            repos_root = Path(temporary)
            repository = repos_root / "example-app"
            (repository / ".git").mkdir(parents=True)
            skill_root = repository / ".agents/skills/example-skill"
            skill_root.mkdir(parents=True)
            (skill_root / "SKILL.md").write_text(
                "---\n"
                "name: example-skill\n"
                "description: >\n"
                "  Example project workflow shared by both\n"
                "  supported agents.\n"
                "---\n\n"
                "# Example\n",
                encoding="utf-8",
            )
            claude_skills = repository / ".claude/skills"
            claude_skills.mkdir(parents=True)
            (claude_skills / "example-skill").symlink_to(Path("../../.agents/skills/example-skill"))

            items = generate_catalog.project_skill_items(repos_root, include_claude=True)

        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["availability"], "Project")
        self.assertEqual(
            items[0]["description"],
            "Example project workflow shared by both supported agents.",
        )
        self.assertEqual(items[0]["repository"], "example-app")
        self.assertEqual(items[0]["runtimes"], ["codex", "claude"])
        self.assertEqual(items[0]["source"], "repository")
        self.assertIsNone(items[0]["pathHref"])
        self.assertIsNone(items[0]["sourceUrl"])
        self.assertIsNone(items[0]["repositoryUrl"])
        self.assertIsNone(items[0]["skillsShUrl"])

    def test_runtime_policies_do_not_translate_claude_flags_into_codex(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            metadata = {"disable-model-invocation": "true"}
            self.assertEqual(
                generate_catalog.invocation_policies(root, metadata),
                {"codex": "Automatic", "claude": "Explicit"},
            )
            (root / "agents").mkdir()
            (root / "agents/openai.yaml").write_text(
                "policy:\n  allow_implicit_invocation: false\n"
            )
            self.assertEqual(
                generate_catalog.invocation_policies(root, {}),
                {"codex": "Explicit", "claude": "Automatic"},
            )

    def test_inline_policy_and_unrecognized_values_are_not_misrepresented(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "agents").mkdir()
            manifest = root / "agents/openai.yaml"
            manifest.write_text("policy: {allow_implicit_invocation: false}\n")
            self.assertEqual(generate_catalog.invocation_policies(root, {})["codex"], "Explicit")
            manifest.write_text('policy:\n  allow_implicit_invocation: "false"\n')
            self.assertEqual(generate_catalog.invocation_policies(root, {})["codex"], "Unknown")

    def test_user_scan_distinguishes_owners_and_preserves_same_name_copies(self):
        with (
            tempfile.TemporaryDirectory() as temporary,
            mock.patch.dict(os.environ, {}, clear=True),
        ):
            home = Path(temporary)
            external = home / "external"
            external.mkdir()
            (external / "SKILL.md").write_text(
                "---\nname: example\ndescription: External skill\n---\n"
            )
            for folder in (
                home / ".agents/skills",
                home / ".claude/skills",
                home / ".codex/skills",
            ):
                folder.mkdir(parents=True)
            (home / ".agents/skills/example").symlink_to(external)
            (home / ".claude/skills/alias").symlink_to(external)
            copy = home / ".codex/skills/example"
            copy.mkdir()
            (copy / "SKILL.md").write_bytes((external / "SKILL.md").read_bytes())
            (home / ".agents/skills/broken").symlink_to(home / "missing")
            warnings = []
            settings = {
                "codex": {
                    "skills": {"config": [{"path": str(external / "SKILL.md"), "enabled": False}]}
                }
            }
            items = generate_catalog.user_skill_items(
                [], home, warnings, settings, include_claude=True
            )
            self.assertEqual(len(items), 2)
            self.assertEqual(len({item["id"] for item in items}), 2)
            shared = next(item for item in items if len(item["observations"]) == 2)
            self.assertEqual(shared["runtimes"], ["codex", "claude"])
            self.assertEqual(shared["management"], "External owner")
            self.assertEqual(shared["localOverrides"]["codex"], "Disabled locally")
            self.assertTrue(warnings)

    def test_arbitrary_claude_override_values_never_enter_the_snapshot(self):
        with (
            tempfile.TemporaryDirectory() as temporary,
            mock.patch.dict(os.environ, {}, clear=True),
        ):
            home = Path(temporary)
            skill = home / ".claude/skills/example"
            skill.mkdir(parents=True)
            (skill / "SKILL.md").write_text("---\nname: example\ndescription: Fixture\n---\n")
            settings = {
                "claude": {
                    "skillOverrides": {"example": "https://private.invalid/?token=fixture-secret"}
                }
            }
            items = generate_catalog.user_skill_items([], home, [], settings, include_claude=True)
            self.assertEqual(len(items), 1)
            self.assertNotIn("fixture-secret", json.dumps(items))
            self.assertNotIn("localOverrides", items[0])
            settings["claude"]["skillOverrides"]["example"] = "user-invocable-only"
            items = generate_catalog.user_skill_items([], home, [], settings, include_claude=True)
            self.assertEqual(items[0]["localOverrides"], {"claude": "User-only policy"})

    def test_config_summary_omits_values_and_snapshot_tolerates_absent_claude(self):
        with (
            tempfile.TemporaryDirectory() as temporary,
            mock.patch.dict(os.environ, {}, clear=True),
        ):
            home = Path(temporary)
            config = home / ".codex/config.toml"
            config.parent.mkdir()
            config.write_text(
                'model_provider = "sensitive-value"\n[mcp_servers.private]\n'
                'command = "sensitive-value"\n[hooks]\nStop = "sensitive-value"\n'
            )
            with (
                mock.patch.object(Path, "home", return_value=home),
                mock.patch.object(
                    generate_catalog,
                    "run_json_command",
                    side_effect=[{"installed": []}, FileNotFoundError()],
                ),
            ):
                snapshot = generate_catalog.build_runtime_snapshot(include_claude=True)
            self.assertNotIn("sensitive-value", json.dumps(snapshot))
            self.assertTrue(snapshot["warnings"])
            self.assertEqual(snapshot["configuration"][0]["mcpServerCount"], 1)
            self.assertEqual(snapshot["configuration"][0]["hookEventCount"], 1)
            self.assertEqual(snapshot["items"], [])

    def test_humanizes_use_railway_without_an_acronym(self) -> None:
        self.assertEqual(generate_catalog.humanize_name("use-railway"), "Use Railway")

    def test_project_snapshot_links_locked_skills_to_their_upstream_source(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            repos_root = Path(temporary)
            repository = repos_root / "example-app"
            (repository / ".git").mkdir(parents=True)
            skill_root = repository / ".agents/skills/apple-design"
            skill_root.mkdir(parents=True)
            (skill_root / "SKILL.md").write_text(
                "---\nname: apple-design\ndescription: Apple design reference.\n---\n",
                encoding="utf-8",
            )
            (repository / "skills-lock.json").write_text(
                '{"version":1,"skills":{"apple-design":'
                '{"source":"emilkowalski/skills","sourceType":"github",'
                '"skillPath":"skills/apple-design/SKILL.md"}}}',
                encoding="utf-8",
            )

            items = generate_catalog.project_skill_items(repos_root)

        self.assertEqual(items[0]["sourceLabel"], "Emil Kowalski")
        self.assertEqual(
            items[0]["sourceUrl"],
            "https://github.com/emilkowalski/skills/blob/main/skills/apple-design/SKILL.md",
        )
        self.assertEqual(
            items[0]["repositoryUrl"],
            "https://github.com/emilkowalski/skills",
        )
        self.assertEqual(
            items[0]["skillsShUrl"],
            "https://skills.sh/emilkowalski/skills/apple-design",
        )

    def test_verified_commit_applies_only_to_the_exact_lock_entry(self) -> None:
        entry = {
            "source": "emilkowalski/skills",
            "skillPath": "skills/animate/SKILL.md",
            "computedHash": "a" * 64,
        }
        evidence = {"commits": [{**entry, "commit": "c" * 40}]}
        pinned = "https://github.com/emilkowalski/skills/blob/" + "c" * 40
        moving = "https://github.com/emilkowalski/skills/blob/main"
        cases = (
            ("exact", {}, pinned, "c" * 40),
            ("renamed repository", {"source": "emilkowalski/skill"}, pinned, "c" * 40),
            ("updated skill", {"computedHash": "b" * 64}, moving, None),
            ("other path", {"skillPath": "skills/x/SKILL.md"}, moving, None),
            ("declared ref", {"ref": "v1"}, moving.replace("main", "v1"), None),
        )
        with mock.patch.object(generate_catalog, "load_json", return_value=evidence):
            for label, change, prefix, commit in cases:
                with self.subTest(label):
                    fields = generate_catalog.locked_source_fields({**entry, **change})
                    self.assertTrue(fields["sourceUrl"].startswith(prefix + "/skills/"))
                    self.assertEqual(fields["verifiedCommit"], commit)

    def test_source_commit_evidence_is_complete_and_unambiguous(self) -> None:
        commits = generate_catalog.load_json(generate_catalog.SOURCE_COMMITS)["commits"]
        identities = {(e["source"], e["skillPath"], e["computedHash"]) for e in commits}
        self.assertEqual(len(identities), len(commits))
        for entry in commits:
            self.assertRegex(entry["commit"], r"^[0-9a-f]{40}$")
            self.assertRegex(entry["computedHash"], r"^[0-9a-f]{64}$")
            self.assertNotIn(entry["source"], generate_catalog.SOURCE_ALIASES)

    def test_linked_user_skills_name_their_owner(self) -> None:
        remote = mock.Mock(stdout="git@github-work:example/workflows.git\n")
        with mock.patch.object(generate_catalog.subprocess, "run", return_value=remote):
            self.assertEqual(
                generate_catalog.github_repository_url(Path("/x")),
                "https://github.com/example/workflows",
            )
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            checkout = root / "workflows"
            (checkout / ".git").mkdir(parents=True)
            (checkout / "skills-lock.json").write_text(
                json.dumps(
                    {
                        "version": 1,
                        "skills": {
                            "vendored": {
                                "source": "emilkowalski/skill",
                                "skillPath": "skills/vendored/SKILL.md",
                                "computedHash": "d" * 64,
                            }
                        },
                    }
                )
            )
            with mock.patch.object(
                generate_catalog,
                "github_repository_url",
                return_value="https://github.com/example/workflows",
            ):
                vendored, authored = (
                    generate_catalog.linked_skill_source(checkout / f"skills/{name}/SKILL.md", name)
                    for name in ("vendored", "authored")
                )
                for broken in ("<<<<<<< HEAD", "[]", '{"skills":{"vendored":{"source":"a/b"}}}'):
                    (checkout / "skills-lock.json").write_text(broken)
                    with self.subTest(broken):
                        fallback = generate_catalog.linked_skill_source(
                            checkout / "skills/vendored/SKILL.md", "vendored"
                        )
                        self.assertEqual(fallback["sourceLabel"], "example/workflows")
            apple = generate_catalog.linked_skill_source(root / "xcode-skills/a/SKILL.md", "a")
            unknown = generate_catalog.linked_skill_source(root / "loose/a/SKILL.md", "a")
        self.assertEqual(vendored["sourceLabel"], "Emil Kowalski")
        self.assertEqual(vendored["repositoryUrl"], "https://github.com/emilkowalski/skills")
        self.assertEqual(authored["sourceLabel"], "example/workflows")
        self.assertEqual(
            authored["sourceUrl"],
            "https://github.com/example/workflows/blob/HEAD/skills/authored/SKILL.md",
        )
        self.assertEqual(apple, {"sourceLabel": "Apple (Xcode)"})
        self.assertEqual(unknown, {})


if __name__ == "__main__":
    unittest.main()
