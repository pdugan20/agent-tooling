# Set up agent tooling

For Patrick or a maintainer applying the selected setup to a Mac. Codex is the primary harness; use Claude Code
when its native harness is useful. Selecting a Claude model through a provider does not select the Claude Code setup.

## Current command boundary

The default commands configure Codex. Claude Code has an independent, explicit setup path:

| Command | Behavior |
| --- | --- |
| `npm run setup` | Bootstraps Codex, installs its selected CLI plugins, and verifies Codex |
| `npm run bootstrap` | Links Codex instructions and shared skills; applies selected Codex settings |
| `bash scripts/bootstrap.sh --cloud` | Links Codex instructions and the everyday skills on a Codex Cloud machine |
| `npm run setup:check` | Checks Codex links, CLI plugins, skill overrides, and selected MCP configuration |
| `npm run setup:claude` | Installs Claude's TypeScript language server if missing, bootstraps Claude, installs its selected plugins, and verifies Claude |
| `npm run bootstrap:claude` | Links instructions, skills, and output styles into the active Claude profile; configures its settings and context hook |
| `npm run setup:check:claude` | Checks the active Claude profile, selected plugins, and language servers |
| `npm run plugins:refresh:codex` | Refreshes the CLI-managed Codex plugin set and reapplies Codex configuration fixes |
| `npm run plugins:refresh:claude` | Refreshes only the selected optional Claude plugins |
| `npm run mcp:check` | Compares CLI-visible MCP authentication state with the repository's authentication policy |
| `npm run verify` | Checks repository content; does not verify the signed-in desktop session |

Using a Claude model through a Codex provider requires only the Codex path. Optional Claude commands do not run
Codex setup. Codex setup, bootstrap, and checks honor `CODEX_HOME`, falling back to `~/.codex`; shared user skills use `~/.agents/skills`.

## Apply the Codex setup

Prerequisites:

- macOS, Node.js 26.13 or newer in the 26.x line (the default in [`.nvmrc`](../.nvmrc)), and Python 3.11 or newer;
  [`.python-version`](../.python-version) records the repository baseline. Node.js 24.19 or newer in the 24.x line is also supported.
- Codex CLI with `plugin` and `plugin marketplace` commands, and GitHub CLI.
- Existing CLI sign-ins and access to the configured marketplaces.

From your chosen checkout location:

```bash
gh repo clone pdugan20/agent-tooling
cd agent-tooling
npm run setup
```

The scripts resolve this checkout from their own location. They refuse to replace existing non-matching instruction
or skill paths. Compare an existing copy with the canonical source before moving it aside; preserve divergent work.

Start a fresh Codex chat afterward. Review the entries in
[`config/codex-managed-plugins.txt`](../config/codex-managed-plugins.txt) in the desktop Plugins interface and complete
required connector authentication. Product sign-ins, secrets, permissions, and developer toolchains remain local.

Successful installation ends with `codex setup verified.` and `codex setup is complete.`
Use `npm run mcp:check` separately after connector authentication; a reported blocker is policy, not a live proof
that an upstream bug still exists.

Setup preserves extra skills, plugin installations, marketplaces, and unrelated settings. It does not remove legacy
links or reconcile undeclared plugins. Conflicting selected links stop bootstrap; inspect and preserve the existing
path before resolving ownership. Checks require the selected plugins and no enabled Superpowers plugin; a conflict
can stop configuration or fail verification without removing anything. Setup is not transactional: earlier successful additions remain
if a later step fails. Rerun after resolving the reported conflict.

Refresh also preserves unselected plugins and marketplaces. It updates marketplace snapshots by selected name,
refreshes the selected plugin IDs, and reapplies that harness's settings. Retiring old entries requires a separate
review of their owners; no setup or refresh command removes them automatically.

## Set up a Codex Cloud environment

For iOS tasks, follow the [Cloud runbook](../global/reference/codex-cloud.md). It covers
first use, tool versions, app skills and a private iPhone preview check.

For other projects, prepare a reusable filesystem as follows. Codex Cloud doesn't sync
personal skills or files under `~/.codex` from a Mac.

1. Add `pdugan20/agent-tooling` to the environment's repositories next to the project. Codex refreshes an
   environment's repositories in the background, and the links point into that checkout, so later changes here can
   reach new chats without another setup.
2. In the setup chat, run `bash scripts/bootstrap.sh --cloud` from the agent-tooling checkout as the user that runs
   Codex. It needs Bash and no packages.
3. Publish the environment. In a new chat, ask which AGENTS.md files and skills loaded.

To add skills from another repository in the environment, pass their folders, as in
`bash scripts/bootstrap.sh --cloud ../other-repo/skills/example`. Keep that repository in the environment, because the
links point into it.

Use `bash scripts/bootstrap.sh --cloud --add-only` with the same folder arguments to keep
links outside the list when adding skills to a computer that's already in use.

The command links the shared instructions and the everyday skills in
[`config/cloud-skills.txt`](../config/cloud-skills.txt). Check the active catalog for project skills, especially
when a task starts above the project root. Pass missing skill folders explicitly. The command leaves
settings, hooks, plugins and MCP servers alone, and it stops if the environment already has a different `AGENTS.md`. Private notes
stay on the Mac. When that list changes, run the command again from the
environment's edit chat, publish, and check a new chat. Existing links pick up changes to their files without that.

## Use optional Claude Code support

Install Claude Code separately, with Xcode or a Swift toolchain providing `sourcekit-lsp`. Then run:

```bash
npm run setup:claude
```

This path installs the TypeScript language server through npm if missing. It leaves Codex configuration and user
skill links alone. Reapply links/settings with `npm run bootstrap:claude`; check with `npm run setup:check:claude`.
Restart Claude Code after setup.

Claude paths honor `CLAUDE_CONFIG_DIR` when set and otherwise use `~/.claude`. Its bootstrap links the shared agreement
as `CLAUDE.md`, links the selected skills, selects the [output style](output-styles.md), and registers the
repository-context hook. That hook checks whether Claude loads `AGENTS.md` natively before supplying fallback context.

Claude's `swift-lsp` and `typescript-lsp` plugins are harness-specific. Their declarations do not add language-server
tools to Codex. See [plugin compatibility](architecture.md#plugins-and-compatibility).

## Project skills and plugins

A project's list is in its `.codex/config.toml`. Everything is off except what the list turns on. A plugin
written there with `enabled = false` was turned down, so it isn't suggested again.

```bash
python3 scripts/project_skills.py show ../some-project
python3 scripts/project_skills.py write ../some-project --without figma
```

`show` reads the project's packages and files, looks them up in `config/project-stacks.json` and prints what to add
or drop. `write` saves the suggestions. To load everything in a project and stop the reminders, use
`write --everything`.

A startup hook runs the same checks when a chat opens, in Codex and Claude Code. In CI, the
`actions/project-skills` action fails when a listed skill is missing. Add a tool to `config/project-stacks.json` to
have it suggested.

Claude Code doesn't read this list. There, the hook covers missing and edited skills and projects without a list.

### How long the skill list can get

Codex gives a chat's skill list 40,000 characters at most. Past that it shortens the longest descriptions, which
makes a skill easier to miss. `show` prints an estimate of a project's total and its five largest parts.

In CI, a pull request fails when the list is over 40,000 characters and the pull request makes it longer. A project
that needs more can raise its own limit with a line in `.codex/config.toml`. The reason is required:

```toml
# skill-list-limit = 45000 The app needs both design plugins
```

CI can't see installed plugins, so it uses the sizes in `config/plugin-sizes.json`. See
[refresh the saved sizes](maintenance.md#refresh-the-saved-plugin-sizes).

## Browse the catalog

```bash
npm ci
npm run catalog
```

The development server binds to `127.0.0.1:4173` with route `/catalog/`; it is loopback-only by default.
To compare installed state, run `npm run catalog:snapshot`, open `/catalog/?runtime=local`, and choose **This Mac**.
The snapshot and its refresh status stay in ignored files. Reload the page after each refresh.

To include canonical skills from immediate child primary repositories, pass your repository collection directory:

```bash
npm run catalog:snapshot -- --repos-root /path/to/repositories
```

Replace `/path/to/repositories` with that directory. Linked worktrees are skipped. Project skills remain owned by
their projects. User skill scans cover `~/.agents/skills`, the active Codex home's `skills` folder, and the active
Claude profile's `skills` folder. Links resolving to the same entrypoint share a row; different files with the same
name remain separate. External entries are observations, not additions to the selected inventory.

The local snapshot also summarizes configuration presence and MCP/hook/skill-override counts without copying
commands, URLs, environment values, or credentials. Expand **Snapshot coverage** for counts and elapsed time
by source. Plugin discovery allows up to four minutes for Codex and 20 seconds for optional Claude discovery.
Pass `--include-claude` to request both. A timeout, malformed response, unexpected empty plugin list, empty requested
project scan or interrupted write leaves the previous snapshot intact. **This Mac** shows the incomplete
source and last verified refresh. Check the named source, then repeat the command with the same options.
The notice clears after a complete refresh. A machine with skills and no plugins can report zero plugins.
If you deliberately removed all previously listed plugins, verify that with the client and pass
`--confirm-empty-plugins codex` or `--confirm-empty-plugins claude` for that refresh. Configuration still
listing plugins, a failed read or a malformed response always blocks publication.
System/admin skills, plugin skill trees, nested project skill
directories, and effective project or managed policy remain outside the scan.

Skill details distinguish declared Codex and Claude invocation policies and show observed local overrides. Automatic
eligibility is not a promise that a runtime will invoke the skill, and file presence does not prove session availability.
Use the [machine audit checklist](maintenance.md#audit-a-machine) when reconciling a whole machine.

## Develop this repository

Install Node.js from `.nvmrc`, Python 3.11 or newer, and these verification tools:

```bash
nvm use
npm ci
python3 -m pip install pre-commit==4.6.1
brew install actionlint gitleaks lychee typos-cli zizmor
pre-commit install --hook-type pre-commit --hook-type pre-push
npm run verify
```

Use a Python environment if the system Python refuses package installation. Ensure `python3` resolves to that
environment rather than an older macOS system Python; setup uses the standard-library `tomllib` module.
The `ci` job runs the same verification entry point on both the default Node.js 26 and supported Node.js 24,
with a fresh dependency installation for each. External link checks run separately on a schedule.
See [quality tooling](quality-tooling.md).

## Troubleshoot setup

- **A link already exists:** compare its target and contents; bootstrap will not replace it automatically.
- **A capability is missing:** inspect its delivery source, selected profile, and current chat's available tools and skills.
  A downloaded cache or catalog row does not prove that the active chat can use it.
- **CLI and desktop disagree:** check the versions and binary paths independently. The shell's `codex` can differ
  from the desktop runtime, and CLI inventory is not a complete account or workspace inventory.
- **A config change seems ignored:** check trusted project overrides and the active profile, then start a new chat.
  See [Codex configuration layers](architecture.md#instructions-and-configuration).

For account, provider, or OpenCodex problems, follow the private-note routing in the shared working agreement.
Keep machine-specific recovery steps and account observations outside this repository.
