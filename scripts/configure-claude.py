#!/usr/bin/env python3

import argparse
import json
import os
import shlex
import tempfile
from pathlib import Path

OFFICIAL_SUPERPOWERS = "superpowers@claude-plugins-official"
# Selected by earlier versions of this setup; removed from settings when found.
RETIRED_PLUGINS = ("superpowers@superpowers-configured",)
EXPLICIT_PERSONAL_SKILLS = ("review-animations",)
# ASD-STE100 Simplified Technical English. Applies to every response the main
# agent writes, in every session, with no invocation. See
# global/output-styles/simple-english.md and docs/output-styles.md.
OUTPUT_STYLE = "simple-english"
RETIRED_SKILLS = (
    "execute-plan",
    "formal-spec",
    "production-hardening",
    "strict-tdd",
    "write-plan",
)
# The hook supplies AGENTS.md only when native Claude loading does not apply.
# See its version and project-file checks before adding compatibility shims.
# See global/hooks/agents_md_context.py.
AGENTS_MD_HOOK = Path(__file__).resolve().parents[1] / "global/hooks/agents_md_context.py"
AGENTS_MD_HOOK_MATCHER = "startup|clear|compact"
# Checks an agent's git push against the branch's real base. See
# global/hooks/agent_push_scope.py. It fetches the base, so it gets a longer timeout.
PUSH_SCOPE_HOOK = Path(__file__).resolve().parents[1] / "global/hooks/agent_push_scope.py"
PUSH_SCOPE_HOOK_MATCHER = "Bash"
PUSH_SCOPE_HOOK_TIMEOUT = 30
# Sends a reply back once when it mentions a pull request without the link pair
# from global/AGENTS.md. See global/hooks/pr_link_check.py. Stop takes no matcher.
PR_LINK_HOOK = Path(__file__).resolve().parents[1] / "global/hooks/pr_link_check.py"
# Puts the motion standards in context after an edit that changes motion.
# See global/hooks/motion_review.py.
MOTION_REVIEW_HOOK = Path(__file__).resolve().parents[1] / "global/hooks/motion_review.py"
MOTION_REVIEW_HOOK_MATCHER = "Edit|Write|MultiEdit|Bash"
# Says when a project's skills are missing or it was never set up.
# See global/hooks/project_skills_check.py.
PROJECT_SKILLS_HOOK = Path(__file__).resolve().parents[1] / "global/hooks/project_skills_check.py"


def ensure_hook(
    data: dict[str, object], event: str, matcher: str | None, hook_path: Path, timeout: int
) -> None:
    hooks = data.setdefault("hooks", {})
    if not isinstance(hooks, dict):
        raise ValueError("hooks must be a JSON object")
    groups = hooks.setdefault(event, [])
    if not isinstance(groups, list):
        raise ValueError(f"hooks.{event} must be a JSON array")

    # Drop earlier copies, including ones that point at a previous checkout path.
    def is_managed(group: object) -> bool:
        return isinstance(group, dict) and any(
            isinstance(hook, dict) and hook_path.name in str(hook.get("command", ""))
            for hook in group.get("hooks", [])
        )

    groups[:] = [group for group in groups if not is_managed(group)]
    group: dict[str, object] = {} if matcher is None else {"matcher": matcher}
    group["hooks"] = [
        {
            "type": "command",
            "command": f"python3 {shlex.quote(str(hook_path))}",
            "timeout": timeout,
        }
    ]
    groups.append(group)


def ensure_agents_md_hook(data: dict[str, object], hook_path: Path) -> None:
    ensure_hook(data, "SessionStart", AGENTS_MD_HOOK_MATCHER, hook_path, 10)


def ensure_push_scope_hook(data: dict[str, object], hook_path: Path) -> None:
    ensure_hook(data, "PreToolUse", PUSH_SCOPE_HOOK_MATCHER, hook_path, PUSH_SCOPE_HOOK_TIMEOUT)


def ensure_pr_link_hook(data: dict[str, object], hook_path: Path) -> None:
    ensure_hook(data, "Stop", None, hook_path, 10)


def ensure_motion_review_hook(data: dict[str, object], hook_path: Path) -> None:
    ensure_hook(data, "PostToolUse", MOTION_REVIEW_HOOK_MATCHER, hook_path, 10)
    # Earlier versions also held replies at the end of a turn.
    groups = data["hooks"].get("Stop", [])
    for group in groups:
        group["hooks"] = [
            hook for hook in group["hooks"] if hook_path.name not in str(hook.get("command", ""))
        ]
    groups[:] = [group for group in groups if group["hooks"]]


def update_settings(
    data: dict[str, object],
    agents_md_hook: Path = AGENTS_MD_HOOK,
    push_scope_hook: Path = PUSH_SCOPE_HOOK,
    pr_link_hook: Path = PR_LINK_HOOK,
    motion_review_hook: Path = MOTION_REVIEW_HOOK,
    project_skills_hook: Path = PROJECT_SKILLS_HOOK,
) -> dict[str, object]:
    existing_plugins = data.get("enabledPlugins", {})
    if isinstance(existing_plugins, dict) and existing_plugins.get(OFFICIAL_SUPERPOWERS) is True:
        raise ValueError(
            "Official Superpowers is enabled. Existing settings were preserved; "
            "its session bootstrap makes strict workflows automatic. Disable it and rerun."
        )
    plugins = data.setdefault("enabledPlugins", {})
    overrides = data.setdefault("skillOverrides", {})
    if not isinstance(plugins, dict) or not isinstance(overrides, dict):
        raise ValueError("enabledPlugins and skillOverrides must be JSON objects")

    data["outputStyle"] = OUTPUT_STYLE
    for plugin in RETIRED_PLUGINS:
        plugins.pop(plugin, None)
    for skill in EXPLICIT_PERSONAL_SKILLS:
        overrides[skill] = "user-invocable-only"
    for skill in RETIRED_SKILLS:
        overrides.pop(skill, None)
    ensure_agents_md_hook(data, agents_md_hook)
    ensure_push_scope_hook(data, push_scope_hook)
    ensure_pr_link_hook(data, pr_link_hook)
    ensure_motion_review_hook(data, motion_review_hook)
    ensure_hook(data, "SessionStart", "startup", project_skills_hook, 10)
    return data


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--settings", type=Path, required=True)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    data = json.loads(args.settings.read_text()) if args.settings.exists() else {}
    try:
        update_settings(data)
    except ValueError as error:
        parser.error(str(error))

    rendered = json.dumps(data, indent=2) + "\n"
    if args.dry_run:
        print(rendered, end="")
        return

    args.settings.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(
        dir=args.settings.parent,
        prefix=f".{args.settings.name}.",
        text=True,
    )
    try:
        with os.fdopen(fd, "w") as handle:
            handle.write(rendered)
        os.replace(temporary, args.settings)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


if __name__ == "__main__":
    main()
