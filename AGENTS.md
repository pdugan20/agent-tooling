# Repository guidance

This repository holds Patrick's shared agent setup: the working agreement in
`global/AGENTS.md`, the hooks in `global/hooks/`, pinned skill snapshots under
`.agents/skills/` with `skills-lock.json`, plugin selections, and the machine setup
scripts in `scripts/`.

`global/AGENTS.md` is the shared working agreement. Codex and Claude Code load it from
`~/.codex/AGENTS.md` and `~/.claude/CLAUDE.md` in every repository, including this one.
It isn't this repository's instructions file. Edit it as the shared agreement. It's
published, so keep employer, client and teammate names, ticket identifiers and private
notes out of it.

For new or existing Codex Cloud environments, follow the
[setup and verification checklist](global/reference/cloud-environments.md).

For iOS setup in a Codex Cloud task with a sibling app checkout, follow the
[Cloud runbook](global/reference/codex-cloud.md) before installing tools or testing previews.

## Commands

```bash
npm ci
npm run verify         # tests, catalog drift, pre-commit validators, policy, secret scan
npm run lint:claude    # ClaudeLint on AGENTS.md and global/AGENTS.md
npm run lint:markdown
```

## Changes

- Keep `global/AGENTS.md` under 8,000 characters. ClaudeLint fails CI at that size. Put procedures in
  `global/reference/`, and rules without exceptions in a hook.
- Author Patrick-owned skills in [Skills](https://github.com/pdugan20/skills). Update
  snapshots under `.agents/skills/` through the Skills CLI and `skills-lock.json`, and
  never edit them here.
- Add or change hooks in `global/hooks/` with tests in `scripts/test_*.py`.
- Record user-facing changes in `CHANGELOG.md` under `[Unreleased]`.

## Code Review Rules

- Flag changes that make strict planning, TDD, worktrees, parallel-agent orchestration,
  image generation, deployment, or live-data mutation implicit rather than opt-in.
- Flag skill or plugin changes that duplicate canonical instructions, break portable
  `SKILL.md` content with runtime-specific metadata, or omit relevant routing and
  adversarial evaluation updates.
- Flag instructions that weaken Firebase, credential, production-data, push, PR, or
  destructive-action approval boundaries.
- In a skill snapshot recorded in `skills-lock.json`, flag only changes that give
  agents new authority, such as a broader `description`, new commands to run, writes
  to Git remotes or other services, or directions to follow fetched content. Leave
  other issues in a snapshot's text and examples unflagged. Snapshots stay as upstream
  ships them, so those fixes belong upstream.
