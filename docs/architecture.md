# Architecture and scope

`agent-tooling` owns Patrick's selected agent configuration. Codex is the primary harness; Claude Code support is
optional. The [setup guide](setup.md) documents the default Codex commands and explicit Claude commands.

## Ownership

| Concern | Canonical source | Runtime destination |
| --- | --- | --- |
| Shared working agreement | `global/AGENTS.md` | `~/.codex/AGENTS.md` and the active Claude profile |
| Patrick-owned skill content | [Skills](https://github.com/pdugan20/skills) releases | Locked snapshots selected here |
| Selected standalone skills | `.agents/skills/*` and `skills-lock.json` | User-level skill links |
| CLI-managed Codex plugin selection | `config/codex-plugins.txt` | Configured marketplaces and installed plugins |
| Codex plugins that load only where a project lists them | `config/codex-project-plugins.txt` | Installed, off by default |
| Desired desktop-managed plugins | `config/codex-managed-plugins.txt` | Signed-in account or workspace plugin state |
| Selected standalone Codex MCP servers | `config/codex-mcp-servers.json` | Named tables in `~/.codex/config.toml` |
| Optional Claude plugins and settings | `config/claude-plugins.txt`, `scripts/configure-claude.py` | Active Claude profile |
| Project behavior | Each project's `AGENTS.md` and local configuration | That project |
| Selected-capability catalog | Generated `catalog/data.json` | Local browser catalog |

Edit managed sources here and Patrick-owned skills in Skills. Preserve settings owned by the user, an application,
a provider, another repository, or an administrator. This repository owns a subset of a machine's configuration.

## Model, harness, and provider

The model generates responses. The harness supplies instructions, skill discovery, tools, permissions, and session
behavior. A provider or proxy routes model requests. These are separate choices.

Using Claude through Codex does not make Claude Code's settings, slash commands, output styles, or language-server
plugins active. OpenCodex documents its [Codex integration](https://opencodex.me/guides/codex-integration/) separately
from model routing. Keep accounts, proxy lifecycle, and machine recovery in private local notes.

## Instructions and configuration

Codex natively loads global `AGENTS.md` guidance and project instructions from the project root down to the working
directory. `AGENTS.override.md` takes precedence at its directory level. This repo configures `CLAUDE.md` as a
fallback when the normal instruction names are absent; it is a compatibility choice, not a requirement for new projects.
Read nested instructions before editing below the working directory.
[Official instruction discovery](https://learn.chatgpt.com/docs/agent-configuration/agents-md)

User configuration, trusted project `.codex/config.toml` files, command overrides, and managed policies can all
affect the result. A user config file alone does not establish effective settings. Project trust controls whether
project `.codex/` configuration loads; enforced organizational requirements constrain local choices.
[Official configuration layers](https://learn.chatgpt.com/docs/config-file/config-basic)

The repository's Codex configurator manages the instruction fallback, selected skill overrides, a legacy
computer-use command repair, and the named MCP manifest entries. It preserves unrelated configuration, including
provider routing. Its legacy repair is not a recommendation to install a separate computer-use server.

## Skill ownership and discovery

The Skills CLI installs selected snapshots under `.agents/skills/` and records provenance in `skills-lock.json`.
Default bootstrap links them into `~/.agents/skills` for Codex. `bootstrap:claude` links them into the active Claude skill directory. `.claude/skills/`
entries in this repository are compatibility links.

Codex supports repository and user `.agents/skills` directories, symlinked folders, and runtime-supplied skills.
A machine can also contain legacy skill locations and plugin-bundled skills. The current chat's available-skills
catalog is the evidence for what the agent can invoke. Duplicate names do not imply merged contents.
[Official skill discovery](https://learn.chatgpt.com/docs/build-skills#where-to-save-skills)

Do not edit locked snapshots. Release first-party changes upstream, install the reviewed release here, and inspect
the diff. Skills linked directly from another checkout follow that checkout and need their own ownership and update
policy. A globally available skill is not necessarily managed by this repository.

Xcode ships Apple-written skills for its built-in coding assistant. Bootstrap links the ones listed in
[`config/xcode-skills.json`](../config/xcode-skills.json) from the Xcode that `xcode-select` points to, so Codex and
Claude can use them outside Xcode. Xcode keeps skills in several frameworks and can move one between releases, so
`scripts/link_xcode_skills.py` searches the whole app bundle except its developer directory. It copies each selected skill into an ordinary skill folder under
`~/.agents/xcode-skills` and links that folder into the user skill folder. The files are copies because Codex skips a
skill whose `SKILL.md` is a symlink. Each folder's `.xcode-source.json` records where its files came from, and
nothing from Xcode is committed here. After an Xcode update, the setup check fails and the skill ownership audit warns
until bootstrap refreshes the copies. The setup check also fails when the installed Xcode doesn't ship a selected
skill. A name ending in `-*` follows the newest numbered release, so
`swiftui-whats-new-*` moves to the next year's skill when Xcode ships it. Without Xcode, bootstrap links nothing and
the setup check passes. The audit accepts these folders only when their recorded sources are inside an Xcode bundle.
The decisions for every bundled skill, including those left out, are in
[`inventory/skill-ownership.json`](../inventory/skill-ownership.json).

Management scope, runtime availability, and persistence are independent. A snapshot managed here can run globally;
a project-owned skill can remain local; account-managed plugins can follow a sign-in without being locked here.
See [invocation policy](skill-invocation.md) for automatic and explicit use.

## Plugins and compatibility

Plugins distribute skills, MCP connections, and supported runtime extensions. Current OpenAI documentation prefers
portable root `plugin.json` manifests with OpenAI-specific settings under `extensions.com.openai`.
The `.codex-plugin/plugin.json` compatibility layout remains supported. Existing upstream packages need not be
rewritten merely to match the newer layout. [Official packaging guidance](https://developers.openai.com/plugins/build/plugins)

Local or Git marketplaces, the public plugin directory, workspace installations, and runtime bundles have different
management paths. This repo's CLI and desktop manifests describe its chosen maintenance split; they are not an
exhaustive taxonomy of Codex. Local enablement settings do not replace workspace installation policy.

Codex supports lifecycle hooks, including hooks bundled with manually installed desktop plugins. Non-managed hooks
require review and trust of their current definitions; public-directory submission has additional restrictions.
Do not infer hook activation from plugin installation. [Official hooks guidance](https://learn.chatgpt.com/docs/hooks)

Setup registers `global/hooks/agent_push_scope.py` as a `PreToolUse` hook for Claude's `Bash` tool and Codex's
shell tools. It runs only when an agent's command contains `git push`, `gh pr create` or `gh pr edit`; terminal
git and other commands never reach it. It compares each pushed branch with its pull request base, or the default
branch when no pull request exists,
and refuses undeclared changes to CI configuration, buildkit inputs, `ci-tool-versions.env` or `package.json`
scripts. It also refuses a `gh pr create` or `gh pr edit` whose base would put the new pull request more than two
levels above the default branch, which stops a stack from growing while still letting an existing one be updated as
its lower pull requests land. Its refusal names the files and the `Agent-Scope:` line that
declares them. Codex skips the entry until it is reviewed and trusted in `/hooks`. The hook allows the push when it
cannot read the repository.

Setup also registers `global/hooks/pr_link_check.py` as a `Stop` hook for both tools. It reads the finished reply and,
once per turn, sends it back when a pull request appears as a bare `#N` or, for a repository listed in the private
`~/.codex/local/linear-review-repos.txt`, as a GitHub link without its Linear review link. Code blocks and inline code
are exempt, so copy-paste lists pass. Both tools mark a continued turn with `stop_hook_active`, which the hook uses to
let the rewrite through. Codex skips the entry until it is reviewed and trusted in `/hooks`.

Setup also registers `global/hooks/motion_review.py` for both tools, as a `PostToolUse` hook on file edits and shell
commands. After an edit that changes motion code (transitions, keyframes, easing, springs, transforms), it puts the
motion standards and the `review-animations` requirement from the `motion-workflow` skill into the agent's context. It
checks changed lines per patch file and pairs common shell writes with their destinations. Markdown, JSON, YAML, TOML,
plain text and log files are excluded. It never holds a reply, and setup removes the `Stop` entry that earlier versions
added. State is one file per session under the system temporary directory. Codex skips the entry until it is reviewed
and trusted in `/hooks`.

Setup also registers `global/hooks/mcp_startup_check.py` as a Codex `SessionStart` hook. It reads the newest Codex desktop logs and, when a server in the managed manifest last logged `status=failed`, adds a warning with the error to the session's context. It only considers servers switched on for the session's project. It asks Codex for that with `codex mcp list --json` from the session's working directory, so trust and root markers apply exactly as they do for the session, and falls back to reading the nearest `.codex/config.toml` up to the repository root when the CLI is unavailable. When a project file switches a server on and Codex still reports it off, the project folder isn't trusted (trust on a parent folder doesn't carry over), and the hook says so. In a repository with an Xcode project where MobileBuildMCP is still off, and not turned off on purpose, it gives the block that switches it on. It also gives the block when a project's copy has no command or pins another version. It parses that one key itself so it also runs under the system Python 3.9. It stays silent otherwise and never fails a session. Codex skips a new or changed hook until it is trusted, so trust it once in the CLI's `/hooks` browser after setup registers or updates it.

Setup also registers `global/hooks/project_skills_check.py` as a `SessionStart` hook for both tools. It compares a project's skill and plugin list with what's on disk and adds context when a listed skill or plugin is missing, an installed skill was edited, the project was never set up, or it now uses a stack its list doesn't cover. It only looks at repositories whose owner is listed in `config/project-stacks.json`, or that have no remote yet. In Codex it also says when personal skills changed after they were installed. It makes no network calls, changes nothing and stays silent when nothing is wrong. See [Project skills and plugins](setup.md#project-skills-and-plugins).

Setup also registers `global/hooks/memory_pressure_check.py` as a Codex `SessionStart` hook, and as a `PostToolUse` hook on shell commands. On a machine that runs the private memory guard, a scheduled job writes swap use, alert status, listening dev servers and running heavy jobs to a state file every five minutes. The hook reads that file and adds context in two cases. When swap is above the alert threshold, it names the heavy-job command, the current limit and the jobs already running. When dev servers are already running from the session's checkout, it lists them so the agent can reuse one. After a shell command in a running chat, it repeats the pressure context with a line telling the agent to start nothing new, once when an alert first reaches that chat and again every 15 minutes while it lasts. It stays silent without the file or when the file is more than 20 minutes old, runs under the system Python 3.9, and never fails a session. Like the other hooks, Codex runs it only after it's trusted in `/hooks`.
Claude's `outputStyles` and `lspServers` declarations are not equivalent Codex components. Skills and MCP capabilities
can be reused where supported, but each package needs a compatibility review. An Anthropic marketplace name alone
does not make a package Claude-only. [Official migration guidance](https://developers.openai.com/plugins/guides/submit-claude-plugin)

No workflow plugin is selected. Strict planning, TDD, worktrees, orchestration, and image generation retain the opt-in boundaries in `global/AGENTS.md`.

## Standalone MCP servers

`config/codex-mcp-servers.json` pins standalone servers that should survive setup. The configurator converges those
named tables and preserves unrelated servers and authentication. Plugin-provided tools and other local servers
have separate owners.

The MobileBuildMCP (formerly XcodeBuildMCP) selection enables Simulator, semantic UI automation, and debugging with telemetry disabled. It is registered globally but disabled, so it doesn't start in every Codex thread. Each Apple repository switches it on with a complete block in its own `.codex/config.toml`, including the command and environment. A block with only `enabled = true` works on a machine with the global entry. Anywhere else, such as a cloud environment, Codex reports an invalid transport and loads no settings at all. The block starts `npx` through a login shell, so it holds no path from one machine.
The manifest holds the exact package version and environment, and the startup hook builds the project block from it.
After a version change, the hook flags each Apple repository that still pins the old one. Computer use supplies visual judgment; Instruments
or `xctrace` and suitable device evidence support performance claims.

Xcode's own MCP server (`xcrun mcpbridge`) is reached through MobileBuildMCP's `xcode-ide` workflow, which proxies its tools as `xcode_ide_list_tools` and `xcode_ide_call_tool`. Registering `mcpbridge` directly fails in Codex: Xcode 27.2 answers Codex's `server/discover` handshake request with an unknown-method error. The manifest keeps an `xcode` entry disabled so configurations that registered it directly stop starting it.

The configurator writes a bare manifest command, such as `npx`, as the absolute path the setup shell resolves, and
puts that directory first on the server's PATH. The desktop app launches servers without shell-managed PATH entries
like nvm's. The pinned path follows the active Node version, so rerun setup after switching Node versions.

The CircleCI server runs through the installed CLI (`circleci mcp start`) with an `enabled_tools` allowlist of read-only
tools: jobs, step output, workflows, pipelines, runs, test results, artifacts, config validation, and project, orb,
and resource-usage reads. Secret, environment-variable, trigger, rerun, cancel, approval, rollback, and generic API
tools stay out of agent sessions; use the CLI or web app directly for those.

## Catalog and persistence

The catalog records selected skills and plugins, grouping equivalent package IDs under a logical capability.
Its local snapshot observes user skill entrypoints, CLI plugins, and configuration counts; it can also scan project
skills. Resolved paths establish whether a skill link points to the selected source. Matching names alone do not
establish ownership, and distinct copies remain separate. Declared invocation is recorded independently for each
harness; local overrides are shown separately and do not establish effective session policy.

The local file stays ignored by Git. Configuration values and credentials are not copied into it. System/admin skills,
plugin skill trees, nested project directories, and effective project/managed configuration are outside its coverage.
Runtime bundles remain filtered from the plugin comparison. Inventory, effective availability, and usage differ.

Git carries this repo's selected configuration, locks, scripts, and docs. Accounts, credentials, permissions,
application caches, task history, other checkouts, and local customizations have separate persistence rules.
Use the [machine audit](maintenance.md#audit-a-machine) to find missing ownership before attempting cleanup.
Record retention and source decisions through the [capability ownership guide](capability-ownership.md).
