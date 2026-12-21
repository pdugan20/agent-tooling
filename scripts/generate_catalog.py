#!/usr/bin/env python3

"""Generate the portable catalog and optional machine-local runtime snapshot."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import tempfile
import time
import tomllib
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
CATALOG_ROOT = ROOT / "catalog"
CATALOG_DATA = CATALOG_ROOT / "data.json"
RUNTIME_DATA = CATALOG_ROOT / "runtime-data.local.json"
CODEX_RUNTIME_MARKETPLACES = {"openai-bundled", "openai-primary-runtime"}
HIDDEN_RUNTIME_PLUGIN_IDS = {"codex-app-tools@openai-bundled"}
PLUGIN_METADATA = CATALOG_ROOT / "plugin-metadata.json"
SKILLS_LOCK = ROOT / "skills-lock.json"
SOURCE_COMMITS = ROOT / "config/skill-source-commits.json"
AGENT_TOOLING_REPOSITORY = "https://github.com/pdugan20/agent-tooling"
PATRICK_SKILLS_SOURCE = "pdugan20/skills"
# Renamed GitHub repositories that locks can still name. GitHub redirects each old name.
SOURCE_ALIASES = {"emilkowalski/skill": "emilkowalski/skills"}

UPSTREAM_SOURCE_LABELS = {
    "shadcn-ui/ui": "shadcn/ui",
    "addyosmani/web-quality-skills": "Addy Osmani",
    "ast-grep/agent-skill": "ast-grep",
    "benjitaylor/skills": "Benji Taylor",
    "vercel-labs/agent-skills": "Vercel Labs",
    "currents-dev/playwright-best-practices-skill": "Currents",
    "dadederk/ios-accessibility-agent-skill": "Daniel Devesa Derksen-Staats",
    "emilkowalski/skills": "Emil Kowalski",
    "getsentry/MobileBuildMCP": "Sentry",
    "maplibre/maplibre-agent-skills": "MapLibre",
    "onewave-ai/claude-skills": "OneWave AI",
    PATRICK_SKILLS_SOURCE: "Pat Dugan",
    "Prisma-Labs-Dev/apple-skills": "Prisma Labs",
    "railwayapp/railway-skills": "Railway",
    "twostraws/swiftui-agent-skill": "Paul Hudson",
    "vercel-labs/skills": "Vercel Labs",
}

SKILL_PRIORITY = {
    "feature-delivery": 1,
    "code-native-ui-ideation": 2,
    "bootstrap-repository": 3,
    "scaffold-mintlify-site": 4,
    "review-mintlify-docs": 5,
    "generate-mintlify-reference": 6,
    "write-mintlify-changelog": 7,
    "mobilebuildmcp": 8,
    "tune-mobile-client-performance": 9,
    "integrate-app-intents": 10,
    "run-remote-dev-server": 11,
    "swiftui-pro": 12,
    "apple-design": 13,
    "animate-expo": 14,
    "review-animations": 15,
    "find-animation-opportunities": 16,
    "animation-vocabulary": 17,
    "emil-design-eng": 18,
    "pick-ui-library": 19,
    "improve-animations": 20,
    "animation-performance": 21,
    "choreograph": 22,
    "gestures": 23,
    "remove-animations": 24,
    "break-ui": 25,
    "mobile-native": 26,
    "learn-taste": 27,
    "ui-research": 28,
}


class CatalogError(Exception):
    """Raised when canonical catalog inputs are incomplete or invalid."""


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def display_path(path: Path) -> str:
    try:
        return path.relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def github_file_url(repository_url: str, path: str, ref: str = "main") -> str:
    """Return a browser URL for a file in a GitHub repository."""
    return f"{repository_url.rstrip('/')}/blob/{ref}/{path.lstrip('/')}"


def canonical_source(source: str | None) -> str | None:
    """Return the current name of a lock entry's source repository."""
    return SOURCE_ALIASES.get(source, source) if source else None


def verified_source_commit(lock_entry: dict[str, Any]) -> str | None:
    """Return the upstream commit checked against this exact lock entry, if it names no ref."""
    if lock_entry.get("ref"):
        return None
    identity = (
        canonical_source(lock_entry.get("source")),
        lock_entry.get("skillPath"),
        lock_entry.get("computedHash"),
    )
    for entry in load_json(SOURCE_COMMITS)["commits"]:
        if (entry["source"], entry["skillPath"], entry["computedHash"]) == identity:
            return entry["commit"]
    return None


def locked_source_fields(lock_entry: dict[str, Any]) -> dict[str, Any]:
    """Return the upstream link and revision evidence for one skills-lock.json entry."""
    verified_commit = verified_source_commit(lock_entry)
    return {
        "sourceUrl": github_file_url(
            f"https://github.com/{canonical_source(lock_entry['source'])}",
            lock_entry["skillPath"],
            lock_entry.get("ref") or verified_commit or "main",
        ),
        "lockedRef": lock_entry.get("ref"),
        "verifiedCommit": verified_commit,
        "contentHash": lock_entry.get("computedHash"),
    }


def linked_skill_source(skill_path: Path, name: str) -> dict[str, Any]:
    """Name the owner of a user skill linked from another checkout or from Xcode.

    The checkout's lock names a vendored skill's upstream. Otherwise its origin owns the skill.
    """
    if skill_path.parent.parent.name == "xcode-skills":
        return {"sourceLabel": "Apple (Xcode)"}
    repository = next((path for path in skill_path.parents if (path / ".git").exists()), None)
    if repository is None:
        return {}
    lock_path = repository / "skills-lock.json"
    try:
        entry = load_json(lock_path)["skills"][name]
        source, fields = canonical_source(entry["source"]), locked_source_fields(entry)
    except (OSError, ValueError, KeyError, TypeError):
        # No usable lock entry. Provenance must not block the inventory, so name the checkout.
        repository_url = github_repository_url(repository)
        if not repository_url:
            return {}
        source = repository_url.removeprefix("https://github.com/")
        relative = skill_path.relative_to(repository).as_posix()
        fields = {"sourceUrl": github_file_url(repository_url, relative, "HEAD")}
    return {
        "sourceLabel": UPSTREAM_SOURCE_LABELS.get(source, source),
        **fields,
        **provenance_fields(source="local", source_url=fields["sourceUrl"]),
    }


def github_repository_url(repository: Path) -> str | None:
    """Resolve a checkout's origin to an HTTPS GitHub repository URL."""
    completed = subprocess.run(
        ["git", "config", "--get", "remote.origin.url"],
        cwd=repository,
        check=False,
        capture_output=True,
        text=True,
    )
    remote = completed.stdout.strip()
    # An SSH config can alias github.com per account, such as git@github-work:owner/repository.git.
    remote = re.sub(r"^git@github-[\w-]+:", "git@github.com:", remote)
    if remote.startswith("git@github.com:"):
        remote = f"https://github.com/{remote.removeprefix('git@github.com:')}"
    elif remote.startswith("ssh://git@github.com/"):
        remote = f"https://github.com/{remote.removeprefix('ssh://git@github.com/')}"
    if not remote.startswith("https://github.com/"):
        return None
    return remote.removesuffix(".git")


def github_repository_from_url(url: str | None) -> str | None:
    """Return the canonical repository root for a GitHub URL."""
    if not url:
        return None
    match = re.match(r"^https://github\.com/([^/]+)/([^/#?]+)", url)
    if not match:
        return None
    owner, repository = match.groups()
    return f"https://github.com/{owner}/{repository.removesuffix('.git')}"


def provenance_fields(
    *,
    source: str,
    source_url: str | None = None,
    repository_url: str | None = None,
    skill_name: str | None = None,
) -> dict[str, str | None]:
    """Build stable repository, directory, and source-identity metadata."""
    repository_url = repository_url or github_repository_from_url(source_url)
    owner = (
        repository_url.removeprefix("https://github.com/").split("/", 1)[0]
        if repository_url
        else None
    )
    repository_slug = repository_url.removeprefix("https://github.com/") if repository_url else None
    brand = "openai" if source == "openai" else "claudecode" if source == "anthropic" else None
    return {
        "brand": brand,
        "ownerAvatarUrl": f"https://github.com/{owner}.png?size=96" if owner else None,
        "repositoryUrl": repository_url,
        "skillsShUrl": (
            f"https://skills.sh/{repository_slug}/{skill_name}"
            if repository_slug and skill_name
            else None
        ),
    }


def read_frontmatter(path: Path) -> dict[str, str]:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n") or "\n---\n" not in text[4:]:
        raise CatalogError(f"{display_path(path)} has no YAML frontmatter")

    block = text[4 : text.index("\n---\n", 4)]
    result: dict[str, str] = {}
    lines = block.splitlines()
    index = 0
    while index < len(lines):
        line = lines[index]
        if line.startswith((" ", "\t")) or ":" not in line:
            index += 1
            continue
        key, value = line.split(":", 1)
        value = value.strip()
        if value in {">", ">-", ">+", "|", "|-", "|+"}:
            style = value[0]
            continuation: list[str] = []
            index += 1
            while index < len(lines) and (
                not lines[index].strip() or lines[index].startswith((" ", "\t"))
            ):
                continuation.append(lines[index].strip())
                index += 1
            result[key.strip()] = (
                " ".join(part for part in continuation if part)
                if style == ">"
                else "\n".join(continuation).strip()
            )
            continue
        result[key.strip()] = value.strip("\"'")
        index += 1
    return result


def read_plugin_entries(path: Path) -> list[str]:
    return [
        line.strip()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]


def read_skill_version(path: Path) -> str:
    match = re.search(r'(?m)^\s+version:\s*["\']?([^"\'\s]+)', path.read_text(encoding="utf-8"))
    return match.group(1) if match else "Git"


def humanize_name(name: str) -> str:
    special_names = {
        "figma": "Figma",
        "github": "GitHub",
        "swiftui": "SwiftUI",
        "use": "Use",
        "mobilebuildmcp": "MobileBuildMCP",
    }
    return " ".join(
        special_names.get(part, part.upper() if len(part) <= 3 else part.title())
        for part in name.split("-")
    )


def read_skill_interface(
    skill_root: Path, frontmatter: dict[str, str]
) -> tuple[str | None, str | None, str]:
    agents_manifest = skill_root / "agents/openai.yaml"
    if not agents_manifest.exists():
        return None, None, "Automatic"

    text = agents_manifest.read_text(encoding="utf-8")
    display_name_match = re.search(r'(?m)^\s+display_name:\s*["\']?(.+?)["\']?\s*$', text)
    description_match = re.search(r'(?m)^\s+short_description:\s*["\']?(.+?)["\']?\s*$', text)
    policy_block = re.search(r"(?m)^policy:\s*\n((?:[ \t]+[^\n]*\n?|\n)*)", text)
    implicit_match = re.search(
        r"(?m)^\s+allow_implicit_invocation:\s*(true|false)\s*(?:#.*)?$",
        policy_block.group(1) if policy_block else "",
    )
    display_name = display_name_match.group(1).strip("\"'") if display_name_match else None
    description = description_match.group(1).strip("\"'") if description_match else None
    if not implicit_match:
        inline = re.search(r"(?m)^policy:\s*\{([^}]+)\}\s*$", text)
        if inline:
            implicit_match = re.search(
                r"\ballow_implicit_invocation:\s*(true|false)\s*(?:,|$)", inline.group(1)
            )
    invocation = "Automatic"
    if implicit_match:
        invocation = "Automatic" if implicit_match.group(1) == "true" else "Explicit"
    elif "allow_implicit_invocation" in text:
        invocation = "Unknown"
    return display_name, description, invocation


def invocation_policies(skill_root: Path, frontmatter: dict[str, str]) -> dict[str, str]:
    """Declared packaging policy, not proof of effective runtime availability."""
    return {
        "codex": read_skill_interface(skill_root, frontmatter)[2],
        "claude": (
            "Explicit"
            if frontmatter.get("disable-model-invocation", "").lower() == "true"
            else "Automatic"
        ),
    }


def common_invocation(policies: dict[str, str]) -> str | None:
    values = set(policies.values())
    return next(iter(values)) if len(values) == 1 else None


def runtime_configuration(
    home: Path, warnings: list[str], *, include_claude: bool = False
) -> tuple[list[dict[str, Any]], dict]:
    """Summarize configuration without copying commands, URLs, environment values or secrets."""
    codex_home = Path(os.environ.get("CODEX_HOME", home / ".codex"))
    claude_home = Path(os.environ.get("CLAUDE_CONFIG_DIR", home / ".claude"))
    records = []
    settings = {}
    for runtime, path in (
        ("codex", codex_home / "config.toml"),
        ("claude", claude_home / "settings.json"),
        ("claude-mcp", claude_home / ".mcp.json"),
        ("claude-user", home / ".claude.json"),
    ):
        if runtime != "codex" and not include_claude:
            continue
        record = {"runtime": runtime, "path": str(path), "exists": path.is_file()}
        records.append(record)
        if not path.is_file():
            continue
        try:
            data = tomllib.loads(path.read_text()) if runtime == "codex" else load_json(path)
            if not isinstance(data, dict):
                raise ValueError("expected object")
            if runtime == "codex":
                skill_config = data.get("skills", {})
                if not isinstance(skill_config, dict) or not isinstance(
                    skill_config.get("config", []), list
                ):
                    raise ValueError("invalid skill configuration")
            elif runtime == "claude" and not isinstance(data.get("skillOverrides", {}), dict):
                raise ValueError("invalid skill overrides")
            settings[runtime] = data
            record["mcpServerCount"] = len(data.get("mcp_servers", data.get("mcpServers", {})))
            record["hookEventCount"] = len(data.get("hooks", {}))
            record["skillOverrideCount"] = (
                len(data.get("skills", {}).get("config", []))
                if runtime == "codex"
                else len(data.get("skillOverrides", {}))
            )
            record["hasProviderRouting"] = bool(
                data.get("model_provider") or data.get("model_providers")
            )
        except (OSError, ValueError, TypeError, AttributeError):
            settings.pop(runtime, None)
            warnings.append(f"Could not summarize {runtime} configuration; review it locally.")
    return records, settings


def user_skill_items(
    canonical_skills: list[dict[str, Any]],
    home: Path,
    warnings: list[str],
    settings: dict,
    *,
    include_claude: bool = False,
) -> list[dict[str, Any]]:
    """Observe standalone entrypoints, grouping aliases only when their resolved files match."""
    codex_home = Path(os.environ.get("CODEX_HOME", home / ".codex"))
    claude_home = Path(os.environ.get("CLAUDE_CONFIG_DIR", home / ".claude"))
    selected = {(ROOT / item["path"]).resolve(): item for item in canonical_skills}
    groups: dict[Path, dict[str, Any]] = {}
    roots = (
        ("codex", home / ".agents/skills"),
        ("codex", codex_home / "skills"),
        ("claude", claude_home / "skills"),
    )
    for runtime, root in roots:
        if runtime == "claude" and not include_claude:
            continue
        if not root.is_dir():
            continue
        try:
            directories = sorted(root.iterdir())
        except OSError:
            warnings.append(f"Could not scan {runtime} user skill directory.")
            continue
        for directory in directories:
            if directory.name.startswith("."):
                continue
            path = directory / "SKILL.md"
            if directory.is_symlink() and not directory.exists():
                warnings.append(f"Broken {runtime} skill link: {directory.name}")
                continue
            if not path.is_file():
                continue
            try:
                resolved = path.resolve()
                frontmatter = read_frontmatter(path)
                name = frontmatter.get("name")
                if not name:
                    raise CatalogError("skill has no name")
                if resolved not in groups:
                    policies = invocation_policies(path.parent, frontmatter)
                    item = (
                        dict(selected[resolved])
                        if resolved in selected
                        else {
                            "availability": "Global",
                            "description": frontmatter.get("description", ""),
                            "displayName": read_skill_interface(path.parent, frontmatter)[0]
                            or humanize_name(name),
                            "featured": 550,
                            "id": "observed-skill:" + str(resolved),
                            "name": name,
                            "path": str(resolved),
                            "source": "local",
                            "sourceLabel": "External owner",
                            "sourceUrl": None,
                            "type": "skill",
                            "version": "Unverified",
                            "invocationByRuntime": policies,
                            **linked_skill_source(resolved, name),
                        }
                    )
                    item.update(
                        {
                            "runtimes": [],
                            "observations": [],
                            "state": "Observed",
                            "management": "Selected here"
                            if resolved in selected
                            else "External owner",
                        }
                    )
                    groups[resolved] = item
                item = groups[resolved]
                if runtime not in item["runtimes"]:
                    item["runtimes"].append(runtime)
                item["observations"].append(
                    {
                        "runtime": runtime,
                        "path": str(path),
                        "resolvedPath": str(resolved),
                        "alias": directory.name,
                    }
                )
                if runtime == "codex":
                    disabled = settings.get("codex", {}).get("skills", {}).get("config", [])
                    for entry in disabled:
                        if isinstance(entry, dict) and isinstance(entry.get("path"), str):
                            configured = Path(entry["path"]).expanduser().resolve()
                            if entry.get("enabled") is False and configured in (
                                resolved,
                                resolved.parent,
                            ):
                                item.setdefault("localOverrides", {})[runtime] = "Disabled locally"
                else:
                    override = settings.get("claude", {}).get("skillOverrides", {}).get(name)
                    labels = {
                        "on": "Automatic eligibility policy",
                        "off": "Disabled locally",
                        "ask": "Ask policy",
                        "user-invocable-only": "User-only policy",
                    }
                    if isinstance(override, str) and override in labels:
                        item.setdefault("localOverrides", {})[runtime] = labels[override]
            except (CatalogError, OSError, ValueError, RuntimeError):
                warnings.append(f"Could not read {runtime} skill: {directory.name}")
    items = list(groups.values())
    for item in items:
        item["invocationByRuntime"] = {
            runtime: policy
            for runtime, policy in item["invocationByRuntime"].items()
            if runtime in item["runtimes"]
        }
        item["invocation"] = common_invocation(item["invocationByRuntime"])
    return items


def skill_item(
    skill_path: Path,
    *,
    source: str = "local",
    source_label: str = "Managed here",
    source_url: str | None = None,
) -> dict[str, Any]:
    skill_root = skill_path.parent
    frontmatter = read_frontmatter(skill_path)
    name = frontmatter.get("name")
    if not name or name != skill_root.name:
        raise CatalogError(f"{display_path(skill_path)} name must match its directory")

    display_name, short_description, _ = read_skill_interface(skill_root, frontmatter)
    policies = invocation_policies(skill_root, frontmatter)
    resolved_source_url = source_url or github_file_url(
        AGENT_TOOLING_REPOSITORY,
        skill_path.relative_to(ROOT).as_posix(),
    )
    return {
        "availability": "Global",
        "description": short_description or frontmatter.get("description", ""),
        "displayName": display_name or humanize_name(name),
        "featured": SKILL_PRIORITY.get(name, 50),
        "id": f"skill:{name}",
        "invocation": common_invocation(policies),
        "invocationByRuntime": policies,
        "name": name,
        "path": skill_path.relative_to(ROOT).as_posix(),
        "runtimes": ["codex", "claude"],
        "source": source,
        "sourceLabel": source_label,
        "sourceUrl": resolved_source_url,
        "state": "Configured",
        "type": "skill",
        "version": read_skill_version(skill_path),
        **provenance_fields(
            source=source,
            source_url=resolved_source_url,
            skill_name=name,
        ),
    }


def project_skill_items(repos_root: Path, *, include_claude: bool = False) -> list[dict[str, Any]]:
    if not repos_root.is_dir():
        raise CatalogError(f"repositories root does not exist: {repos_root}")

    items: list[dict[str, Any]] = []
    for repository in sorted(
        path for path in repos_root.iterdir() if path.is_dir() and (path / ".git").is_dir()
    ):
        if repository.resolve() == ROOT.resolve():
            continue
        skills_root = repository / ".agents/skills"
        if not skills_root.is_dir():
            continue

        locked_skills: dict[str, Any] = {}
        lock_path = repository / "skills-lock.json"
        if lock_path.is_file():
            lock_data = load_json(lock_path)
            if lock_data.get("version") == 1 and isinstance(lock_data.get("skills"), dict):
                locked_skills = lock_data["skills"]

        for skill_path in sorted(skills_root.glob("*/SKILL.md")):
            skill_root = skill_path.parent
            frontmatter = read_frontmatter(skill_path)
            name = frontmatter.get("name")
            if not name or name != skill_root.name:
                raise CatalogError(f"{display_path(skill_path)} name must match its directory")

            display_name, short_description, invocation = read_skill_interface(
                skill_root, frontmatter
            )
            policies = invocation_policies(skill_root, frontmatter)
            lock_entry = locked_skills.get(name, {})
            upstream_source = (
                canonical_source(lock_entry.get("source")) if isinstance(lock_entry, dict) else None
            )
            source = (
                "personal"
                if upstream_source == PATRICK_SKILLS_SOURCE
                else "third-party"
                if upstream_source
                else "repository"
            )
            source_label = (
                UPSTREAM_SOURCE_LABELS.get(upstream_source, upstream_source)
                if upstream_source
                else repository.name
            )
            repository_url = github_repository_url(repository)
            relative_skill_path = f".agents/skills/{name}/SKILL.md"
            lock_fields = locked_source_fields(lock_entry) if upstream_source else {}
            source_url = lock_fields.get("sourceUrl")
            if not upstream_source and repository_url:
                source_url = github_file_url(repository_url, relative_skill_path)
            claude_skill = repository / ".claude/skills" / name / "SKILL.md"
            runtimes = ["codex"]
            if include_claude and claude_skill.is_file():
                runtimes.append("claude")

            items.append(
                {
                    "availability": "Project",
                    "description": short_description or frontmatter.get("description", ""),
                    "displayName": display_name or humanize_name(name),
                    "featured": 600,
                    "id": f"project-skill:{repository.name}:{name}",
                    "invocation": common_invocation({r: policies[r] for r in runtimes}),
                    "invocationByRuntime": {r: policies[r] for r in runtimes},
                    "name": name,
                    "path": f"{repository.name}/.agents/skills/{name}/SKILL.md",
                    "pathHref": None,
                    "repository": repository.name,
                    "runtimes": runtimes,
                    "source": source,
                    "sourceLabel": source_label,
                    "sourceUrl": source_url,
                    "state": "Installed",
                    "type": "skill",
                    "version": read_skill_version(skill_path),
                    **lock_fields,
                    **provenance_fields(
                        source=source,
                        source_url=source_url,
                        repository_url=repository_url if not upstream_source else None,
                        skill_name=name if upstream_source else None,
                    ),
                }
            )
    return items


def plugin_item(
    capability_id: str,
    installations: list[dict[str, Any]],
    metadata: dict[str, Any],
    index: int,
) -> dict[str, Any]:
    runtime_order = {"codex": 0, "claude": 1}
    installations = sorted(
        installations,
        key=lambda item: (runtime_order.get(item["runtime"], 99), item["pluginId"]),
    )
    plugin_ids = list(dict.fromkeys(item["pluginId"] for item in installations))
    runtimes = list(dict.fromkeys(item["runtime"] for item in installations))
    name = plugin_ids[0].split("@", 1)[0]
    paths = list(dict.fromkeys(item["path"] for item in installations))
    state = (
        "Managed by Codex"
        if all(item["delivery"] == "managed" for item in installations)
        else "Configured"
    )
    source_url = metadata.get("sourceUrl")
    return {
        "availability": "Global",
        "description": metadata["description"],
        "displayName": metadata.get("displayName", humanize_name(name)),
        "featured": 100 + index,
        "id": f"plugin:{capability_id}",
        "installations": installations,
        "invocation": None,
        "name": name,
        "path": metadata.get("path") or (paths[0] if len(paths) == 1 else None),
        "pluginIds": plugin_ids,
        "runtimes": runtimes,
        "source": metadata["source"],
        "sourceLabel": metadata["sourceLabel"],
        "sourceUrl": source_url,
        "state": state,
        "type": "plugin",
        "version": metadata.get("version", "Managed"),
        **provenance_fields(source=metadata["source"], source_url=source_url),
    }


def build_catalog() -> dict[str, Any]:
    plugin_metadata = load_json(PLUGIN_METADATA)

    skill_items: list[dict[str, Any]] = []
    skills_lock = load_json(SKILLS_LOCK)
    locked_skills = skills_lock.get("skills", {})
    upstream_paths = sorted((ROOT / ".agents/skills").glob("*/SKILL.md"))
    upstream_names = {path.parent.name for path in upstream_paths}
    if skills_lock.get("version") != 1 or not isinstance(locked_skills, dict):
        raise CatalogError("skills-lock.json must use the official version 1 schema")
    if upstream_names != set(locked_skills):
        raise CatalogError(
            "skills-lock.json and .agents/skills disagree; "
            f"lock={sorted(locked_skills)}, files={sorted(upstream_names)}"
        )
    for path in upstream_paths:
        lock_entry = locked_skills[path.parent.name]
        source = canonical_source(lock_entry.get("source"))
        source_label = UPSTREAM_SOURCE_LABELS.get(source)
        if not source_label:
            raise CatalogError(f"no catalog source label for locked skill source {source!r}")
        is_patrick_skill = source == PATRICK_SKILLS_SOURCE
        lock_fields = locked_source_fields(lock_entry)
        skill_items.append(
            skill_item(
                path,
                source="personal" if is_patrick_skill else "third-party",
                source_label=source_label,
                source_url=lock_fields["sourceUrl"],
            )
        )

        skill_items[-1].update(lock_fields)

    plugin_groups: dict[str, list[dict[str, Any]]] = {}
    for runtime in ("codex", "claude"):
        manifest_path = ROOT / f"config/{runtime}-plugins.txt"
        for plugin_id in read_plugin_entries(manifest_path):
            capability_id = plugin_metadata[plugin_id].get("capabilityId", plugin_id)
            plugin_groups.setdefault(capability_id, []).append(
                {
                    "delivery": "marketplace",
                    "path": manifest_path.relative_to(ROOT).as_posix(),
                    "pluginId": plugin_id,
                    "runtime": runtime,
                }
            )

    managed_codex_path = ROOT / "config/codex-managed-plugins.txt"
    managed_codex = read_plugin_entries(managed_codex_path)

    configured_ids = {
        installation["pluginId"]
        for installations in plugin_groups.values()
        for installation in installations
    } | set(managed_codex)
    metadata_ids = set(plugin_metadata)
    if configured_ids != metadata_ids:
        missing = sorted(configured_ids - metadata_ids)
        stale = sorted(metadata_ids - configured_ids)
        raise CatalogError(f"plugin metadata mismatch; missing={missing}, stale={stale}")

    for plugin_id in managed_codex:
        capability_id = plugin_metadata[plugin_id].get("capabilityId", plugin_id)
        plugin_groups.setdefault(capability_id, []).append(
            {
                "delivery": "managed",
                "path": "config/codex-managed-plugins.txt",
                "pluginId": plugin_id,
                "runtime": "codex",
            }
        )

    plugin_items = []
    for index, (capability_id, installations) in enumerate(plugin_groups.items()):
        primary_id = installations[0]["pluginId"]
        plugin_items.append(
            plugin_item(
                capability_id,
                installations,
                plugin_metadata[primary_id],
                index,
            )
        )
    items = sorted(skill_items + plugin_items, key=lambda item: (item["featured"], item["name"]))
    return {
        "generatedFrom": [
            ".agents/skills/*/SKILL.md",
            "skills-lock.json",
            "config/skill-source-commits.json",
            "config/codex-plugins.txt",
            "config/codex-managed-plugins.txt",
            "config/claude-plugins.txt",
            "catalog/plugin-metadata.json",
        ],
        "items": items,
        "schemaVersion": 6,
    }


def source_details(plugin_id: str, metadata: dict[str, Any]) -> tuple[str, str]:
    if plugin_id in metadata:
        item = metadata[plugin_id]
        return item["source"], item["sourceLabel"]

    marketplace = plugin_id.rsplit("@", 1)[-1]
    if marketplace in CODEX_RUNTIME_MARKETPLACES:
        return "openai", "Built into Codex"
    if marketplace.startswith("openai-"):
        return "openai", marketplace.replace("-", " ").title()
    if marketplace == "claude-plugins-official":
        return "anthropic", "Anthropic official"
    if marketplace == "personal":
        return "personal", "Personal"
    return "third-party", marketplace.replace("-", " ").title()


def runtime_provenance_fields(
    desired: dict[str, Any] | None,
    *,
    source: str,
    source_url: str | None,
) -> dict[str, str | None]:
    if desired:
        return {
            key: desired.get(key)
            for key in ("brand", "ownerAvatarUrl", "repositoryUrl", "skillsShUrl")
        }
    return provenance_fields(source=source, source_url=source_url)


def include_runtime_plugin(
    plugin_id: str,
    *,
    enabled: bool,
    desired: dict[str, Any] | None,
) -> bool:
    """Keep active plugins and configured drift while hiding runtime plumbing and tombstones."""
    marketplace = plugin_id.rsplit("@", 1)[-1]
    if plugin_id in HIDDEN_RUNTIME_PLUGIN_IDS or marketplace in CODEX_RUNTIME_MARKETPLACES:
        return False
    return enabled or desired is not None


def run_json_command(command: list[str]) -> Any:
    # A cold marketplace lookup can take more than two minutes.
    timeout = 240 if command[0] == "codex" else 20
    completed = subprocess.run(command, check=True, capture_output=True, text=True, timeout=timeout)
    return json.loads(completed.stdout)


def build_runtime_snapshot(
    repos_root: Path | None = None,
    *,
    include_claude: bool = False,
    on_start: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    providers = {}

    def start(name: str) -> float:
        if on_start:
            on_start(name)
        return time.monotonic()

    def record(name: str, started: float, count: int, failed: bool = False):
        providers[name] = {
            "count": count,
            "seconds": round(time.monotonic() - started, 3),
            "failed": failed,
        }

    started = start("Configuration")
    canonical = build_catalog()
    canonical_skills = [item for item in canonical["items"] if item["type"] == "skill"]
    plugin_metadata = load_json(PLUGIN_METADATA)
    desired_ids = {
        (installation["pluginId"], installation["runtime"]): item
        for item in canonical["items"]
        if item["type"] == "plugin"
        for installation in item["installations"]
    }
    warnings: list[str] = []
    configuration, settings = runtime_configuration(
        Path.home(), warnings, include_claude=include_claude
    )
    record("Configuration", started, len(configuration), bool(warnings))
    started = start("User skills")
    prior = len(warnings)
    items = user_skill_items(
        canonical_skills, Path.home(), warnings, settings, include_claude=include_claude
    )
    record("User skills", started, len(items), len(warnings) != prior)

    def plugin_inventory(runtime: str, fallback: Any) -> Any:
        label = f"{runtime.title()} plugins"
        started = start(label)
        try:
            data = run_json_command([runtime, "plugin", "list", "--json"])
            if not isinstance(data, type(fallback)):
                raise ValueError("unexpected inventory shape")
            rows = data.get("installed") if runtime == "codex" else data
            if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
                raise ValueError("unexpected plugin rows")
            config_key = "plugins" if runtime == "codex" else "enabledPlugins"
            if not rows and settings.get(runtime, {}).get(config_key):
                raise ValueError("configured plugins missing")
            required = ("pluginId", "name") if runtime == "codex" else ("id",)
            if not all(
                all(isinstance(row.get(key), str) and row[key].strip() for key in required)
                and isinstance(row.get("enabled"), bool)
                for row in rows
            ):
                raise ValueError("missing plugin identity")
            record(label, started, len(rows))
            return data
        except (OSError, ValueError, subprocess.SubprocessError):
            record(label, started, 0, failed=True)
            warnings.append(f"{runtime.title()} CLI plugin inventory unavailable or empty.")
            return fallback

    codex_data = plugin_inventory("codex", {})
    for index, plugin in enumerate(codex_data.get("installed", [])):
        plugin_id = plugin["pluginId"]
        desired = desired_ids.get((plugin_id, "codex"))
        if not include_runtime_plugin(
            plugin_id,
            enabled=bool(plugin.get("enabled")),
            desired=desired,
        ):
            continue
        source, source_label = source_details(plugin_id, plugin_metadata)
        metadata_source_url = plugin_metadata.get(plugin_id, {}).get("sourceUrl")
        source_url = desired.get("sourceUrl") if desired else metadata_source_url
        capability_id = (
            desired["id"].removeprefix("plugin:")
            if desired
            else plugin_metadata.get(plugin_id, {}).get("capabilityId", plugin_id)
        )
        items.append(
            {
                "capabilityId": capability_id,
                "availability": "Global",
                "description": (
                    desired["description"]
                    if desired
                    else f"Installed Codex plugin from {source_label}."
                ),
                "displayName": desired["displayName"] if desired else humanize_name(plugin["name"]),
                "featured": 200 + (0 if desired else 100) + index,
                "id": f"runtime:codex:{plugin_id}",
                "installations": [
                    {
                        "delivery": (
                            "runtime"
                            if plugin_id.rsplit("@", 1)[-1] in CODEX_RUNTIME_MARKETPLACES
                            else "marketplace"
                        ),
                        "pluginId": plugin_id,
                        "runtime": "codex",
                        "state": "Enabled" if plugin.get("enabled") else "Disabled",
                        "version": plugin.get("version") or "Unknown",
                    }
                ],
                "invocation": None,
                "name": plugin["name"],
                "path": desired["path"] if desired else None,
                "pluginId": plugin_id,
                "runtimes": ["codex"],
                "source": source,
                "sourceLabel": source_label,
                "sourceUrl": source_url,
                "state": "Enabled" if plugin.get("enabled") else "Disabled",
                "type": "plugin",
                "version": plugin.get("version") or "Unknown",
                **runtime_provenance_fields(
                    desired,
                    source=source,
                    source_url=source_url,
                ),
            }
        )

    claude_data = plugin_inventory("claude", []) if include_claude else []
    user_plugins = [plugin for plugin in claude_data if plugin.get("scope") == "user"]
    for index, plugin in enumerate(user_plugins):
        plugin_id = plugin["id"]
        if plugin_id.endswith("@skills-dir"):
            continue
        desired = desired_ids.get((plugin_id, "claude"))
        if not include_runtime_plugin(
            plugin_id,
            enabled=bool(plugin.get("enabled")),
            desired=desired,
        ):
            continue
        source, source_label = source_details(plugin_id, plugin_metadata)
        metadata_source_url = plugin_metadata.get(plugin_id, {}).get("sourceUrl")
        source_url = desired.get("sourceUrl") if desired else metadata_source_url
        capability_id = (
            desired["id"].removeprefix("plugin:")
            if desired
            else plugin_metadata.get(plugin_id, {}).get("capabilityId", plugin_id)
        )
        items.append(
            {
                "capabilityId": capability_id,
                "availability": "Global",
                "description": (
                    desired["description"]
                    if desired
                    else f"Installed Claude plugin from {source_label}."
                ),
                "displayName": (
                    desired["displayName"] if desired else humanize_name(plugin_id.split("@", 1)[0])
                ),
                "featured": 400 + (0 if desired else 100) + index,
                "id": f"runtime:claude:{plugin_id}",
                "installations": [
                    {
                        "delivery": "marketplace",
                        "pluginId": plugin_id,
                        "runtime": "claude",
                        "state": "Enabled" if plugin.get("enabled") else "Disabled",
                        "version": plugin.get("version") or "Unknown",
                    }
                ],
                "invocation": None,
                "name": plugin_id.split("@", 1)[0],
                "path": desired["path"] if desired else None,
                "pluginId": plugin_id,
                "runtimes": ["claude"],
                "source": source,
                "sourceLabel": source_label,
                "sourceUrl": source_url,
                "state": "Enabled" if plugin.get("enabled") else "Disabled",
                "type": "plugin",
                "version": plugin.get("version") or "Unknown",
                **runtime_provenance_fields(
                    desired,
                    source=source,
                    source_url=source_url,
                ),
            }
        )

    items = merge_runtime_plugins(items)

    if repos_root is not None:
        started = start("Project skills")
        projects = project_skill_items(repos_root, include_claude=include_claude)
        record("Project skills", started, len(projects), failed=not projects)
        items.extend(projects)

    return {
        "generatedAt": datetime.now(UTC).isoformat(),
        "providers": providers,
        "items": items,
        "message": (
            "Observed user skill entrypoints and CLI plugin reports; "
            "file presence does not prove active-session availability."
        ),
        "warnings": warnings,
        "configuration": configuration,
        "coverage": {
            "userSkills": True,
            "projectSkills": repos_root is not None,
            "configuration": "Presence and counts only; values are not copied.",
            "excluded": [
                "plugin-bundled skill enumeration",
                "system/admin skills",
                "nested repository skills",
                "effective project/managed configuration",
                "desktop account inventory",
            ],
        },
        "schemaVersion": 6,
    }


def merge_runtime_plugins(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    runtime_order = {"codex": 0, "claude": 1}
    non_plugins = [item for item in items if item["type"] != "plugin"]
    groups: dict[str, list[dict[str, Any]]] = {}
    for item in items:
        if item["type"] == "plugin":
            groups.setdefault(item["capabilityId"], []).append(item)

    merged = []
    for capability_id, group in groups.items():
        primary = next((item for item in group if item.get("path")), group[0])
        installations = [
            installation for item in group for installation in item.get("installations", [])
        ]
        installations.sort(
            key=lambda item: (runtime_order.get(item["runtime"], 99), item["pluginId"])
        )
        runtimes = list(dict.fromkeys(item["runtime"] for item in installations))
        states = {item["state"] for item in installations}
        versions = [f"{humanize_name(item['runtime'])} {item['version']}" for item in installations]
        merged_item = dict(primary)
        merged_item.update(
            {
                "id": f"runtime:capability:{capability_id}",
                "installations": installations,
                "pluginIds": list(dict.fromkeys(item["pluginId"] for item in installations)),
                "runtimes": runtimes,
                "state": states.pop() if len(states) == 1 else "Partial",
                "version": versions[0].split(" ", 1)[1]
                if len(versions) == 1
                else " · ".join(versions),
            }
        )
        merged_item.pop("capabilityId", None)
        merged_item.pop("pluginId", None)
        merged.append(merged_item)

    return non_plugins + merged


def rendered_json(data: dict[str, Any]) -> str:
    return json.dumps(data, indent=2, sort_keys=True) + "\n"


def write_private_json(path: Path, data: dict[str, Any]) -> None:
    """Publish only complete files, with private permissions even on the first write."""
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=path.parent, prefix=".runtime-", suffix=".tmp", delete=False
    ) as temp:
        staged = Path(temp.name)
        try:
            temp.write(rendered_json(data))
            temp.close()
            os.replace(staged, path)
        finally:
            staged.unlink(missing_ok=True)


def refresh_runtime_snapshot(
    repos_root: Path | None, *, include_claude: bool, confirm_empty: list[str]
) -> None:
    """A failed or interrupted refresh leaves the old data and a separate retry notice."""
    status = RUNTIME_DATA.with_name("runtime-refresh.local.json")
    attempt = {
        "attemptedAt": datetime.now(UTC).isoformat(),
        "includeClaude": include_claude,
        "includeProjects": repos_root is not None,
    }

    def mark(*names: str) -> None:
        write_private_json(status, {**attempt, "providers": names})

    snapshot = build_runtime_snapshot(repos_root, include_claude=include_claude, on_start=mark)
    # Zero can be valid on a skill-only machine. A populated provider going
    # empty is ambiguous, including for snapshots predating provider counts.
    for runtime in ("codex", "claude"):
        label = f"{runtime.title()} plugins"
        current = snapshot["providers"].get(label)
        if not current or current["count"] or current["failed"] or runtime in confirm_empty:
            continue
        if RUNTIME_DATA.exists():
            previous = load_json(RUNTIME_DATA)
            current["failed"] = bool(
                previous.get("providers", {}).get(label, {}).get("count")
            ) or any(
                item.get("type") == "plugin" and runtime in item.get("runtimes", [])
                for item in previous["items"]
            )
    failed = []
    for name, result in snapshot["providers"].items():
        print(f"{name} · {result['count']} entries in {result['seconds']} s")
        if result["failed"]:
            failed.append(name)
    if not snapshot["items"] and not failed:
        failed.append("Inventory")
    if failed:
        mark(*failed)
        raise CatalogError(
            f"{', '.join(failed)} unavailable or incomplete. "
            "No snapshot written. Retry npm run catalog:snapshot with the same options."
        )
    mark("Snapshot publication")
    write_private_json(RUNTIME_DATA, snapshot)
    status.unlink(missing_ok=True)


def write_or_check_catalog(*, check: bool) -> None:
    expected = rendered_json(build_catalog())
    if check:
        actual = CATALOG_DATA.read_text(encoding="utf-8") if CATALOG_DATA.exists() else ""
        if actual != expected:
            raise CatalogError("catalog/data.json is stale; run npm run catalog:generate")
        print("Generated catalog data is current.")
        return
    CATALOG_DATA.write_text(expected, encoding="utf-8")
    print(f"Generated {CATALOG_DATA.relative_to(ROOT)}.")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--snapshot-runtime", action="store_true")
    parser.add_argument(
        "--confirm-empty-plugins",
        choices=("codex", "claude"),
        action="append",
        default=[],
        help="Accept a verified removal of all plugins from the named client.",
    )
    parser.add_argument(
        "--include-claude", action="store_true", help="Include Claude Code in the local snapshot."
    )
    parser.add_argument(
        "--repos-root",
        type=Path,
        help="Include project skills from immediate child repositories in the local snapshot.",
    )
    args = parser.parse_args()

    if args.repos_root is not None and not args.snapshot_runtime:
        parser.error("--repos-root requires --snapshot-runtime")

    try:
        if args.check or not args.snapshot_runtime:
            write_or_check_catalog(check=args.check)
        if args.snapshot_runtime:
            refresh_runtime_snapshot(
                args.repos_root,
                include_claude=args.include_claude,
                confirm_empty=args.confirm_empty_plugins,
            )
            print(f"Generated local snapshot {RUNTIME_DATA.relative_to(ROOT)}.")
            print("Open /catalog/?runtime=local and choose This Mac to view it.")
    except (CatalogError, OSError, json.JSONDecodeError, subprocess.CalledProcessError) as error:
        raise SystemExit(f"Catalog generation failed: {error}") from error


if __name__ == "__main__":
    main()
