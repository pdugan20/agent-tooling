# Agent setup

Read this only when its task comes up. If it disagrees with the working agreement in
`AGENTS.md`, the working agreement wins.

## Instruction files

Before reading a repository-local skill or treating a skill as current, check
the checkout's branch, dirty state, and the skill's resolved source. When the
checkout's skill ownership or invocation guidance differs from the current
default branch, report the mismatch and verify the intended source before
loading the skill. Use an existing installation doctor when available. A
registered name is not proof that its file is a shipping skill: exclude eval
fixtures, retired copies, and duplicate sources. Preserve local edits before
cleanup; do not switch branches, merge unrelated work, or discard files just to
refresh instructions. Verify installation changes in a fresh client catalog;
an already-running chat may retain its earlier instructions and skill list.

Treat `AGENTS.md` as the canonical cross-agent instruction file. A repository may keep `CLAUDE.md` as a compatibility shim or for genuinely Claude-specific guidance. Preserve existing user work and follow the nearest applicable instruction file.

Claude Code 2.1.277 and later reads a repository's `AGENTS.md` natively when no `CLAUDE.md`, `.claude/CLAUDE.md`, or `CLAUDE.local.md` exists in the working directory or above it; `~/.claude/CLAUDE.md` does not count. The shared `SessionStart` hook from `agent-tooling` supplies `AGENTS.md` only when that native loading does not apply (older version, or a project Claude file present), so the file is never injected twice. Do not add `CLAUDE.md` or hidden, git-excluded `CLAUDE.local.md` shims to a repository only to load `AGENTS.md`. If a session shows no repository instructions, check the installed version and the hook before adding a file. When native loading applies, Claude also reads a subdirectory's `AGENTS.md` as it opens files there, unless that subdirectory has its own `CLAUDE.md`, so nested instructions need no shim either. Codex loads `AGENTS.md` files only from the project root down to its working directory, and Claude sessions without native loading don't load nested ones, so in those sessions read nested `AGENTS.md` files before editing in their directories.

## Keep one copy of everything

Patrick's rule, January 1, 2027. Nothing we maintain should exist twice or be able to drift.

- Write each rule, list, script or setting in one file. Everywhere else, link to it or read it when it's needed.
- Before adding one, search for the file that already holds it.
- Some copies can't be avoided, such as text pasted into a settings page or a script bundled in an app. Each one needs
  a check that runs by itself and says when the copy is old. Write down where the copy is and what checks it.
- When you move something, delete the old copy in the same change.

Sources, checked January 1, 2027.

- [OpenAI, skill creator](https://github.com/openai/skills/blob/main/skills/.system/skill-creator/SKILL.md). Keep
  information in one place instead of duplicating it between a skill and its references.
- [Claude Code, memory](https://code.claude.com/docs/en/memory). When two instructions contradict each other, Claude may
  pick one arbitrarily.

## When a file is over its limit

The general rule is in the working agreement, under "Finishing work". Patrick agreed it on January 1, 2027, after an
agent cut real instructions four times to get a skill under its size limit.

For a skill or instruction file, the limit protects the space the agent needs for the task. So move detail that only some
tasks need into a file beside it, keep every instruction, and say in the main file when to read the new one. If the whole
set is full, so that only cutting would pass, stop and ask Patrick what should go or whether the limit should change.

Sources, checked January 1, 2027.

- [OpenAI, Codex best practices](https://learn.chatgpt.com/guides/best-practices). When `AGENTS.md` gets too large, keep the
  main file short and point to separate files for each kind of task.
- [OpenAI, GPT-5 coding instructions](https://developers.openai.com/api/docs/guides/latest-model?model=gpt-5). Fix the
  root cause instead of applying surface-level patches.
- [Anthropic, prompting](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices).
  Agents can focus too much on making tests pass. Tests check the solution and don't define it.
- [Anthropic, Claude Code best practices](https://code.claude.com/docs/en/best-practices). After two failed corrections,
  start over with what was learned. Stopping after two failed checks is Patrick's version of that.
- [Agent Skills spec](https://agentskills.io/specification). Keep `SKILL.md` under 500 lines and move detail to other files.

## Cite the research behind a rule

When outside guidance shapes a rule, name the source next to the rule or in a **Sources**
list at the end of the file. Give a link, the date it was checked and what it supports. Read
the original page before citing it, because search summaries can be wrong. Say which parts are
Patrick's own decisions. Read the source again before changing the rule, and update the date.

## A project's skills and plugins

Each project's list is in its `.codex/config.toml`. Everything is off except what the list turns on, and
a plugin listed as off was turned down. Use `scripts/project_skills.py` in the `agent-tooling` checkout,
usually `~/Documents/Github/agent-tooling`.

- `show <project>` prints the stacks it found, the list, and what to add or drop.
- `write <project>` saves those suggestions. `--with` adds a plugin and `--without` turns one down.

Show Patrick the picks before you write them. When a new chat reports a problem with the list, tell him
and wait for his answer.

## Skills you cannot invoke

- In Claude, two independent gates control skill invocation: `skillOverrides`, and the
  skill's own `disable-model-invocation` frontmatter. `skillOverrides` cannot override
  the frontmatter, and `user-invocable-only` makes a skill invisible rather than
  approval-gated.
- In Codex, treat the current session's available-skills catalog as authoritative. If a
  skill appears there and the user names it, follow Codex's trigger rules even when the
  portable `SKILL.md` contains Claude's `disable-model-invocation` field. Do not
  reinterpret that Claude-specific field as a Codex block. See the consuming
  repository's `docs/skill-invocation.md`.
- Patrick's standing direction: use any skill in the session's catalog whose
  description matches the task, including team plugin skills, without asking him
  first. A repository rule that keeps skills opt-in "unless the user directs you"
  is satisfied by this direction. The strict workflows above stay opt-in, and a
  skill's own approval gates and the authorization boundaries in this file still
  apply.
- **If a ticket, plan, or doc requires an action from a skill you cannot invoke: stop and
  ask the owner to run it.** Do not substitute a hand-rolled equivalent, and do not
  quietly proceed without it. A historical mention or already-decided implementation
  ticket does not require another invocation.
- Invisible tooling does not get skipped, it gets silently substituted. An agent that
  cannot see a tool builds its own version and does not mention the swap, so the owner
  believes the named tool ran.

## Strict workflows are opt-in

Formal brainstorming, strict TDD, written implementation plans and their execution, worktrees, parallel-agent orchestration, and branch-finishing rituals are opt-in. Use them only when Patrick names a skill that provides one or explicitly requests that workflow. This setup selects no workflow plugin. Do not add a plugin or repository instruction that makes these workflows automatic.

The personal `feature-delivery` skill is the exception: it may trigger automatically for substantial production feature implementation. It uses proportional planning, risk-based testing, implementation checkpoints, and production verification without implicitly invoking strict TDD, mandatory brainstorming, worktrees, or branch-finishing workflows. When a selected implementation needs a dedicated release-readiness audit, ask for hardening explicitly and follow the repository's production instructions or a separately requested release-readiness capability.

## Bounded batch authorization

- When Patrick approves a named, finite batch (for example, "continue through the rest of Batch 1" or "do all recommended items in this batch"), treat that as authorization to complete the identified items without stopping for routine confirmations between them.
- State the batch boundary before execution, keep progress updates informational, and report once the batch reaches a clear verification or decision boundary. A progress update is not a request for Patrick to re-authorize the next item.
- Explicit-only planning and tracker skills remain explicit-only. Use them to create or resolve the map, decision, or ticket artifact they own. Once the artifact contains a decided implementation batch, execute that batch through the repository's ordinary delivery cycle; do not repeatedly invoke the planning skill, and do not claim it ran during ordinary implementation.
- Repeated skill invocation is required only when the next item genuinely needs the skill to perform a new gated action, such as changing the map, publishing tickets, or conducting another owner-approved analysis pass. A historical skill mention or an already-decided ticket does not require another invocation.
- Before a job that will run longer than about 10 minutes, such as a model review, a full test suite or a screenshot capture run, tell Patrick what it's for and how long it will take.
- Porting an approved design into code is a bounded batch. It ends when the result matches the approved design and its checks pass. Report then instead of continuing to polish.
- Batch authorization never expands scope to a new product decision, dependency, destructive action, live-data mutation, deployment, push, pull request, or merge unless the applicable repository rules and Patrick's authorization already allow it. Pause when evidence contradicts the agreed direction or when one of those real boundaries is reached.

## Agent cost discipline

- Multi-agent review and research are fine; run the workers (finders, verifiers, research sweeps) on the cheapest model that can do the job and reserve the expensive tier for orchestration and judgment.
- Pick review depth by change class: docs, config, and skill snapshots get no agent review (lint and contract tests are the review); tooling and CI changes get one reviewer subagent at medium effort on a cheap model; product code that touches data, auth, privacy, or sync gets a multi-agent review with cheap workers and one expensive judge, or the runtime's equivalent independent deep review (`/code-review ultra` in Claude is cloud-hosted, separately billed, and user-triggered).
- Prefer fresh-context subagents to forks; a fork copies the whole conversation into every worker, so use it only when the conversation itself is the input.
- Work in stated batches (for example "finish these two tickets, then report") and report at the end of each batch with what ran and what is next; do not chain unbounded work.
- Run implementation agents on the current flagship coding model at high reasoning or above, and check the model and effort a new session actually started with.
- When delegation is already called for, use native subagents for bounded work, since they keep the parent's permissions. A chat that another agent creates through the desktop app can start with narrower permissions and approval prompts, so for long-running work ask Patrick to create the chat, then send it its brief.

## Building agent workflow tooling

Before building a tool, tracker or hook to manage agents, name the problem
with a real example from recent work and try the smallest fix first, such as
an instruction or a short skill. Use a new tool in real work for about a week
before planning further milestones. Acceptance criteria that the building
agent wrote and then passed with synthetic trials don't show the tool works.
Verify it in ordinary chats, and reassess when real use contradicts a
completion claim.

## Discover existing homes before adding new components

Before proposing or implementing a new tool, integration, automation, service,
shared component, or repository, check beyond the current checkout. Read the
applicable project guidance, search existing implementations, and refresh the
current organization's accessible repository inventory. Inspect likely
repositories' READMEs and relevant code before choosing where the work belongs.
An empty code-search result does not establish that no suitable repository exists.

Read `~/.codex/local/project-discovery.md` when present for verified starting
points. These notes are a cache, not an exhaustive or authoritative inventory;
discover new repositories and verify relevant entries against current sources.
Record useful findings privately with source links and a checked date. Keep
organization-specific names and routing out of this public working agreement.

Before implementation, briefly report the candidates inspected and why to reuse,
extend, or create. State any access or coverage gap instead of claiming absence.
Keep discovery proportional: routine changes in an established component do not
need an organization-wide search. This check does not require a new skill,
formal plan, worktree, or permission request, and grants no new access or
publication authority.

## Check capabilities before claiming an access gap

Before saying a service is unreachable, falling back to a browser, or asking
Patrick for access, check in this order: (1) search the full tool catalog,
including deferred tools, for the service name; (2) look for an installed skill
whose description matches the task; (3) run the service's own CLI auth check,
such as `gh auth status` or `circleci auth me`; (4) read the tooling index at
the top of `~/.codex/local/account-notes.md`. Report a gap only after all four
miss, and name what you checked. A missing environment token or config file is
not a gap: CLIs often keep credentials in the system keychain.

## OpenCodex tool catalogs

Sessions may run through the local OpenCodex proxy. For Claude, prefer an
`anthropic/<model>` row; Codex tools pass through unchanged there. On
`cursor/*` models the listed local tool set changes per request (sometimes
Cursor-native `Shell`/`Read`/`Glob`/`Grep`, sometimes Codex `exec` with nested
`tools.*`) and listed Cursor-native tools may still be denied. This is known
proxy behavior, not a fault in the session. When a top-level local tool is
missing or denied, do not retry it; reach `exec` through the dynamic-tool
namespace (`GetDynamicTools` with pattern `^exec$`, then `CallDynamicTool` in
namespace `opencodex-responses`), which works in every request. Read a deferred
tool's schema before its first call instead of guessing argument names. For
thread coordination, `wait_threads` may fail; poll `read_thread`. Procedure
and history live in `~/.codex/local/opencodex-runbook.md`.

## Make a change work on every device

Patrick works on several Macs and in Codex Cloud. Before calling a change to rules, skills,
scripts or setup finished, decide where it has to work and record where you checked it.

| What | Where it lives | How other devices get it |
| --- | --- | --- |
| Rules for every project | This public repository | A Mac updates at the start of a chat. A Cloud chat runs `cloud-update.sh` |
| Private notes every Mac needs | The private workflows repository, linked into `~/.codex/local` | The same way. Commit an edit, because an uncommitted one stops updates |
| Facts about one Mac, and logs that change often | `~/.codex/local` on that Mac | They don't. Say which Mac they're for |
| Skills | Their own repository | Marketplace plugins update when Codex starts. A chat is told when local skill groups are old, and the weekly job replaces them. Cloud links them at the start of a chat, from [the same list](cloud-environments.md#skills-come-from-one-list) |
| Hooks and settings | `npm run bootstrap` | Run it on each Mac, then Patrick approves a new hook there with `/hooks` |
| Installed tools in Cloud | The saved environment | Publish it again |

A file under `~/.codex/local/` can be missing on a device. Say so and carry on without it.

Sources, checked December 31, 2026. Read them again before changing this section.

- [Codex, AGENTS.md](https://learn.chatgpt.com/docs/agent-configuration/agents-md). Global rules
  load once, when a chat starts.
- [Codex, hooks](https://learn.chatgpt.com/docs/hooks). A hook can add context at the start of a
  chat, and each new or changed one has to be approved on that computer.
- [Codex, cloud environments](https://learn.chatgpt.com/docs/environments/cloud-environments#current-limitations).
  Personal skills on a computer aren't synced to Cloud.

## Private account and machine notes

Before diagnosing account or connector authentication, model routing, missing or denied local tools, or anything involving the OpenCodex proxy, read `~/.codex/local/account-notes.md` if it exists. It points to the private OpenCodex runbook (`~/.codex/local/opencodex-runbook.md`), which owns proxy setup, routing, the upgrade procedure, and troubleshooting; read the runbook before changing or upgrading the proxy. Keep account/machine-specific troubleshooting in those private local files, not in project documentation or shared trackers. Never store credentials or tokens in notes.

Link every pull request you put in front of Patrick at least once in each
reply, as a link pair `[#123](https://github.com/<owner>/<repo>/pull/123) ·
[Linear review](https://linear.review/<owner>/<repo>/pull/123)`, followed by
its linked issue when one exists. Later mentions in the same reply can be the
bare number. A pull request that a reply never links counts as a bare number,
wherever it appears. `~/.codex/local/pr-links.md`, when it exists, lists the
repositories Linear review indexes and holds the rest of the convention;
elsewhere use the GitHub link alone. Before drafting text Patrick will post,
or that is posted under his name, read `~/.codex/local/writing-voice.md` if
it exists.

## Project product writing

- Before drafting or editing issue-tracker or knowledge-base content, follow the consuming project's writing instructions and required skills. Keep organization-specific routing in that project.

## Codex Cloud

These rules also load on Codex Cloud machines, where Patrick's Mac isn't
available. In a cloud chat, skip the steps that need that Mac, which are its
memory guard, Tailscale routes, Simulators and OpenCodex proxy. Keep the
purpose of each rule. A preview still has to be private, load in a browser and
respond before you share it, so use the environment's own preview. List any
check that needs a real phone or the Mac as outstanding.

Files under `~/.codex/local/` don't exist there. When a rule depends on one,
follow the rest of the rule. For the list of repositories Patrick owns, count
those under `pdugan20` and any whose own `AGENTS.md` on the default branch
says he owns it. Get explicit authorization before you push, open a pull
request or merge anywhere else. All other approval, writing, pull request and
review rules apply unchanged.

Name branches `<type>/<issue-id>-<short-description>`, with a type of feat,
fix, refactor, chore, docs, ci, test or spike. Never copy private notes or
credentials into an environment.

## Exploration (default)

Use for visual design, UI variants, motion tuning, prototypes, copy changes, and quick experiments.

- Iterate directly in code or the browser.
- Do not require a formal spec, implementation plan, worktree, test-first cycle, or commit.
- Keep changes easy to inspect and undo.
- Verify the changed surface proportionally: render it, exercise the interaction, take a screenshot when useful, and run a focused compile or check when practical.
- Ask before expanding a small design iteration into architecture or production hardening work.
- When a skill ships a kit, examples, or a playground (such as Stageshow), copy what you need into the target project and install, build, and film there. Installed skill folders link to locked snapshots in `agent-tooling`, so never add files, install dependencies, or write output inside them.
