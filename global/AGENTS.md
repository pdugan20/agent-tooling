# Personal Codex Working Agreement

Apply this guidance across repositories unless a nearer `AGENTS.md` overrides it.

This file is published in a public repository. Keep employer, client, and
teammate names, ticket identifiers, and private notes out of it; put
organization rules in that organization's repositories and personal notes in
`~/.codex/local/`, which no repository tracks.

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

## Personal branch names

For branches created for Patrick, use the personal policy in
`~/.codex/local/branch-naming/policy.json`. It replaces the app's `codex/`
default: choose the work type, include an existing issue ID when available,
and use a concise lowercase hyphenated description. Ticketless exploration
is allowed. Read the policy before creating or renaming a branch and use a
literal name in a direct Git command or a structured branch-creation tool.
Do not hide branch creation inside scripts, Git aliases, or interactive stdin.
Checking out and continuing existing branches is allowed. Preserve published
branches with open PRs until they finish; do not rename someone else's branches.
This is Patrick's personal preference, not shared repository policy. A matching
personal PreToolUse hook validates supported branch-creation and rename calls.

## Chat titles

Name every new chat or session with a short lowercase slug of one to three
hyphenated words: the project or surface first, then the task when it adds
meaning. Examples: `sony-tv-polish`, `listening-page-polish`, `inflight-eval`,
`opencodex-setup`, `calendar-setup`. Avoid sentences, title case, articles,
dates, ticket noise, and prefixes such as `codex/`. In the Codex app, set the
title with `set_thread_title` once the task is clear in the first turn, and
retitle only when the task changes substantially. In other runtimes, use the
equivalent rename command when one is available. Keep a title Patrick set
himself unless he asks for a new one.

## Completion and handoff reports

When finishing implementation, a substantial batch or a project milestone,
give Patrick the handoff in the first final answer without waiting to be
asked. This applies even when a tool fails. Lead with the outcome and
whether the agreed scope is complete. Cover these points where relevant.

- **Completed** — Explain what changed, what you verified and what is
  available to use. Distinguish local changes, merge, release, deployment
  and rollout when those stages differ.
- **Still outstanding** — Identify what the original request or project
  still requires, including blockers, dependencies and missing verification.
- **Deferred** — Say what was deliberately postponed, why, who owns it and
  where it is tracked. Link existing tickets and flag untracked work.
  Keep optional improvements separate from unfinished commitments.
- **Recommended next steps** — Prioritize the next actions and explain why.
  When there are alternatives, recommend one.
- **Needs your input** — State the exact decision or authorization Patrick
  needs to give, your recommendation and what it blocks.

For work within a larger project, explain where the project stands after
this change. Before claiming project completion, check the agreed acceptance
criteria and applicable tracker status against what was delivered. Flag
discrepancies and say what you could not verify.

Finish independently authorized work before handing off. Keep the report
proportional, omit empty sections and say explicitly when nothing remains
in scope. Ordinary questions and small edits need no structured report.

## Choose the lightest useful mode

### Local preview controls

- Patrick views previews from another device through Tailscale. Never give only localhost, and never give a raw LAN IP address. DHCP changes the address, and local certificates and sign-in allowlists don't cover it. Give the private Tailscale Serve URL with port and route for every preview, and verify it with normal certificate validation, including any sign-in flow, before sharing it. Then confirm the page hydrated by checking that something that runs only in the browser responds, such as the theme following the system setting or a menu opening. When the dev server blocks its scripts for the Tailscale origin, the page still shows its server HTML, so it looks right while nothing on it works. The machine-specific preview command and setup are in `~/.codex/local/account-notes.md`.
- Check UI and runtime changes on a local dev server, shared through a private Tailscale Serve route when Patrick looks from another device. Don't open, wait on, or sign in to a pull request's cloud preview environment unless he asks for it: those take many minutes to deploy, and their sign-in often fails while they start. When repository guidance asks for cloud-preview validation, give the local evidence and say in the pull request that the cloud preview wasn't checked.
- Keep TanStack Query Devtools and its floating launcher disabled in Patrick's local previews across sessions. For projects using Vite, preserve `VITE_SHOW_IN_APP_QUERY_DEV_TOOLS=false` when starting or restarting Vite, including in new worktrees, detached sessions, and sanitized environments. Do not enable it unless Patrick explicitly asks.
- Start a preview through the preview command that `~/.codex/local/account-notes.md` names for its project, when there is one, and stop it with that command once the work it supports is done or handed off. Before you finish, stop any other dev server you started unless Patrick is still using it. A scheduled cleanup stops dev servers that have run from a temporary checkout for more than a day. When Patrick wants one kept longer, mark it with the keep command the account notes give for that cleanup.

### Temporary checkout lifecycle

- Keep permanent repositories in `Documents/Github`. Do not create sibling task-specific clones or worktrees there; reuse the current checkout for ordinary exploration.
- When an isolated checkout is justified and allowed, prefer an existing suitable checkout or an app-managed worktree outside `Github`. This does not make worktrees or strict workflows mandatory. Record its purpose, owner chat, branch, shared-object dependencies, and retirement condition.
- At batch closeout, report which temporary checkouts are still needed and which can be archived or removed. Preserve unfinished work, recoverable Git history, needed ignored configuration, and useful evidence before cleanup; check running processes and dependent checkouts first.
- Use the app's archive action for app-managed worktrees and Git worktree removal for manually managed worktrees. Preserve needed ignored files separately. Local deletion, branch deletion, pushes, and PR changes retain their existing authorization boundaries; do not treat a closed PR or archived chat as permission to discard local work.

### Heavy jobs on a shared machine

- On a shared machine, check its concurrency limits before starting
  implementation. The tooling index in `~/.codex/local/account-notes.md`
  points to them when there are any. Use one existing chat to collect
  decisions and order queue writes across related work. This grants no new
  authority to delegate or publish.
- Run full type checks, typed lint, full test suites and large builds through the heavy-job command that `~/.codex/local/account-notes.md` names for the machine, when there is one. It starts the job right away when there's room and otherwise waits for a running job to finish, so let it wait and don't start the job another way. A check of a few files doesn't need it.
- When the session-start context says the machine is short on memory, stop the dev servers and Simulators you no longer need before starting new work, and reuse a dev server already running from your checkout when it fits the task.
- Check the machine's memory again before you start each dev server, backend, browser test run, checkout, clone or full fetch, not only when the session starts. The account notes name the command. The same alert also reaches a running chat after its shell commands.
- While memory is short, start nothing new. Stop the servers you started that aren't in active use, ask Patrick about any he may still be using, and tell him the machine is slowing his work.
- Count your own servers before adding one. Keep one preview per task you're actively showing Patrick, and stop the previews from work he has finished reviewing.
- Don't make a second checkout or clone of a large repository to rebase or inspect a branch. Rebase in the checkout you already have, or leave a stale base to the landing check.

This rule exists because a chat ran three web servers, two backends, browser test runs and a second full checkout of a large repository for 30 minutes after a memory alert it never saw, while background Git maintenance in the same repository ran away, and the machine stopped responding.

### Exploration (default)

Use for visual design, UI variants, motion tuning, prototypes, copy changes, and quick experiments.

- Iterate directly in code or the browser.
- Do not require a formal spec, implementation plan, worktree, test-first cycle, or commit.
- Keep changes easy to inspect and undo.
- Verify the changed surface proportionally: render it, exercise the interaction, take a screenshot when useful, and run a focused compile or check when practical.
- Ask before expanding a small design iteration into architecture or production hardening work.
- When a skill ships a kit, examples, or a playground (such as Stageshow), copy what you need into the target project and install, build, and film there. Installed skill folders link to locked snapshots in `agent-tooling`, so never add files, install dependencies, or write output inside them.

## Code-native visual ideation

- Use `ui-research` when Patrick asks for UI research, references or how other products solve an interaction.
  Skip it for routine edits and variant requests unless he also asks for research. Keep research read-only.
- Use Mobbin when its screens or flows would help. Verify behavior that screenshots can't show in the product,
  source or documentation. Treat references as evidence only. Preserve required checks and approval boundaries
  in research handoffs.
- If research points to a comparison, recommend `code-native-ui-ideation` in place of upstream's `/prototype`.
  Build variants only when requested.
- Never invoke `product-design:index`, `product-design:ideate`, or use ImageGen unless Patrick explicitly requests image generation or image mockups.
- When Patrick asks to brainstorm, explore, revise, or compare UI directions, use the `code-native-ui-ideation` skill and ideate directly in working code.
- Build runnable variants in the existing project or a lightweight project-native workbench so they can be compared in the browser or relevant simulator.
- Present UI variants through an in-place toggle or keyboard shortcut on the same preview surface; do not send separate demo URLs for each option.
- Do not replace live code variants with generated images, static mockups, or a separate browser-based option picker.
- Treat image generation as opt-in, never inferred from phrases such as “visual revs,” “standalone versions,” “brainstorm,” or “compare directions.”
- Before showing Patrick a screen ported from an approved design, compare it with that design in every state he'll see, including hover, open menus and earlier turns or rows, and fix what differs. A screen he has to correct counts as unfinished.
- Make previews, variants, fixtures, and in-progress screens look and read like the shipped product. Never put "preview", "local", "local only", "mock", "draft", "unsaved", "changes aren't saved", or "coming in a later pass" in screens, badges, banners, status text, notices, button labels, accessible names, or fixture data, even when edits live only in browser state. The one exception is a temporary toggle between versions under comparison, kept visually separate from the product UI. Report caveats such as "nothing is saved yet" to Patrick, never in the interface.
- Never write an ellipsis ("…" or "...") in interface text: menu items, buttons, labels, links, headings, status and loading text, placeholders, toasts, or accessible names. Write "Move", "Add subordinate", "Exporting" and "Loading support relationships", not "Move…" or "Loading…". Remove any you find in text you touch.

### Production

Use when Patrick says `ship`, `merge`, `release`, `PR`, `production`, or `harden`, or clearly asks for production-ready implementation.

- Preserve the chosen design and remove experiment-only paths.
- Add tests according to regression risk; test-first development is optional unless explicitly requested.
- Check relevant accessibility, failure states, loading states, and platform behavior.
- Run focused verification first, then the appropriate broader checks before claiming readiness.
- Do not deploy, mutate production data, push, or open a PR without explicit authorization. In repositories Patrick owns, listed in `~/.codex/local/pr-links.md`, a request to make a change is that authorization: commit it, open the PR and merge it once its checks pass. When the request limits the scope, for example to a local branch or a draft, stop there.
- Repositories may create PR previews automatically, including for drafts. That CI
  behavior alone grants no authority for additional deployment, configuration, or data
  writes. When Patrick explicitly requests preview verification, the request covers the
  necessary non-secret preview values on a documented companion branch named after the
  PR branch, including its push and preview redeploy. An explicitly requested preview
  label can express that intent, but label presence is not required. Preserve earlier
  authorization and honor narrower limits such as read-only or no-push instructions.
  Shared base values, default branches, secrets, data resets, and anything that reaches
  a real environment still require explicit approval. Verify the final deployed revision
  and applied values before accepting preview evidence; a warm URL or values push alone
  is insufficient.
- For a substantial production feature spanning meaningful behavior or multiple subsystems, allow the personal `feature-delivery` skill to apply automatically.

### Hardening

Use only when explicitly requested. Audit edge cases, accessibility, performance, security, observability, test coverage, and release readiness in proportion to the feature's risk.

## Motion and animation work

Load the motion skills at every stage of animation work. Choosing where motion belongs is only the first stage, and the skills that check timing and feel apply later.

- Before building or changing an animation, transition, or page motion, load `animate`. Load `choreograph` too when more than one element moves at once.
- When the motion plays during navigation, loading, or hydration, also load `animation-performance`.
- Before reporting motion work as done or asking Patrick to look at it, run `review-animations` on the result and fix everything it blocks.
- In Claude, `review-animations` is user-invocable only. Stop before reporting the motion and ask Patrick to run `/review-animations` on the change, then fix what it blocks. Don't substitute a review of your own.
- Load them again when the task moves from choosing motion to building it or tuning it. A skill read at the start of a session doesn't cover work done hours later.
- Judge speed on a production build. A dev server spends extra time fetching and compiling before anything moves, so report the time from click to settled page in both builds.
- A transition that starts, or an element that lands where it should, doesn't show that the motion feels right. Check durations, easing, and delays against the skills' standards, and tell Patrick what you couldn't judge from code.
- Motion you copy or keep from existing code counts as motion you build. Review it the same way, and when it fails the review, tell Patrick before you reuse it. Code already in the product is not evidence that he approved its motion.
- Show the review. A reply that reports motion work or asks Patrick to look at it includes the `review-animations` findings table and its decision, or in Claude asks Patrick to run it. If a required review is blocked, explain the blocker in the motion handoff. Keep unrelated replies free of motion disclaimers.
- `global/hooks/motion_review.py` puts these standards in context after a motion edit and reminds you once if the reply omits the review. If it misclassifies an edit, leave the reply unchanged.

This rule exists because a session loaded only the skills for choosing motion and building variants, then built page transitions with `ease-in` and durations over 300ms that Patrick found far too slow. The skills that would have blocked both were installed the whole time. A later session loaded every motion skill, then copied an existing menu's 260ms overshooting open from 60% scale into a new variant and showed it without a review. The review would have blocked all three.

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

## Apple build, Simulator, and runtime evidence

- Prefer the pinned MobileBuildMCP (formerly XcodeBuildMCP) capability for Apple project discovery, builds, tests, launches, semantic Simulator actions, captured runtime logs, and LLDB inspection when its tools are available. It is switched on per Apple project rather than globally: the repository's `.codex/config.toml` sets `[mcp_servers.mobilebuildmcp]` `enabled = true`, which Codex applies only when that repository's own folder is trusted. When an Apple repository still lacks that switch, the session-start hook says so; when the session needs Apple tooling, add and commit it, and tell Patrick the tools load in a new session.
- Reach Xcode's own MCP tools through MobileBuildMCP's Xcode IDE bridge: `xcode_ide_list_tools` lists them and `xcode_ide_call_tool` calls one by name. They act through the running Xcode and the workspace it has open, so use them for work that needs the IDE: SwiftUI previews (`RenderPreview`), Apple documentation search, test plans and targeted tests, build settings and entitlements, string catalogs, and Organizer crash and field-performance data. Use MobileBuildMCP's own tools for headless builds and tests, Simulator UI automation, recordings, and logs, and run one build or test at a time across both. Codex can't register `xcrun mcpbridge` directly: Xcode 27.2 rejects Codex's `server/discover` handshake.
- Keep automated Apple build artifacts bounded. Builds from temporary clones or worktrees must set a stable DerivedData location per canonical project; never allow each worktree path to create a new cache under Xcode's default global DerivedData directory.
- Reuse one DerivedData location for serial automation. For concurrent builds, use a fixed, small pool keyed by worker slot and clean the slot when its task ends; do not create an unbounded cache keyed by task, thread, clone, or worktree ID.
- After `session_show_defaults`, treat a missing or worktree-local `derivedDataPath` as incomplete MobileBuildMCP context. Set it with `session_set_defaults` to a bounded path under `~/DerivedData/<canonical-project>-slot-<n>` before building or testing; use the serial slot unless the task is explicitly running concurrent Apple builds.
- For repository-supported `xcodebuild` fallbacks, pass the same bounded path with `-derivedDataPath`; do not rely on Xcode's implicit global cache location from a temporary checkout.
- Since Xcode 27 the simulator app is Device Hub (`Xcode.app/Contents/Applications/DeviceHub.app`, bundle `com.apple.dt.Devices`); Simulator.app no longer ships, and its absence is not a broken install. Drive simulators yourself through MobileBuildMCP, computer use in Device Hub, or XCUITest, and record them with `xcrun simctl io <device> recordVideo`, which works while the Mac is locked. Never ask Patrick to reproduce or record something a simulator can show; when a skill says otherwise, follow this rule and fix the skill.
- Use computer use for perceptual and visual judgment, Simulator chrome and permissions, coordinate-only or custom-rendered controls, and interactions whose accessibility tree is incomplete. Refresh semantic snapshots after navigation or layout changes; element references are screen-state scoped.
- Use Instruments or `xctrace`, and physical-device or distribution evidence when the performance claim requires them. A successful build, semantic UI snapshot, Simulator stack, or aggregate FPS reading does not establish animation smoothness or device performance.
- For a visual performance problem, use structured automation to reproduce and gather logs, computer use or recordings to judge the visible miss, and Instruments to attribute missed deadlines. Keep the scenario, build, cache, network, and device conditions equivalent across comparisons.
- Fall back to repository-supported `xcodebuild`, `xcrun`, or `simctl` commands when MobileBuildMCP cannot represent the required surface; do not block ordinary Apple work on the integration. When MobileBuildMCP is switched on for the project but its tools are missing from your catalog, find out why before falling back. A session-start hook adds a warning when a managed MCP server last failed to start; otherwise check the Codex desktop logs (`~/Library/Logs/com.openai.codex`) for `server=mobilebuildmcp status=failed`, rerun agent-tooling's setup when they show a startup failure, and tell Patrick the cause, or that a fresh session is needed, rather than falling back silently.

## Firebase and Firestore safety

- Prefer emulators for development, rules tests, destructive experiments, and bulk operations.
- Before any live Firebase operation, identify the active project and state whether it is development, staging, or production.
- Require explicit approval before deploying or mutating live data, Auth users, rules, indexes, functions, or configuration.
- Treat the Admin SDK as privileged: it bypasses Firestore Security Rules and relies on IAM and application checks.
- Never copy raw production data, credentials, tokens, or personal data into prompts, logs, fixtures, or reports.
- For new Firestore query shapes, assess index requirements before treating the implementation as complete.

## Color and theme changes

- Don't treat a contrast ratio as a requirement, and don't add contrast floors, gates or tests, unless Patrick asks for one in the current task. Change a color only for the reason the task names.
- A shared color role or token reaches every surface that reads it. Before changing one, list its consumers. Before calling the change done, screenshot each kind of surface it reaches (controls, toolbars, menus, popovers, cards, tables) in light and dark, and compare against the design reference the project uses.
- Refactors and migrations of color code keep every resolved value the same. Prove it with the repository's resolved-theme snapshot or computed styles, and put any intended visual change in its own pull request.
- Leave values a teammate recently set alone unless the task names them.

This rule exists because a theme pass raised a shared control-edge color to meet a contrast floor. Every button, pill and filter got a hard outline, worst in dark mode, and a teammate had to repair it.

## Errors in the area you change

### Wait for the actual work

- Read the result of each write or launch before waiting. For a generated
  script, check its syntax first. On failure, diagnose it immediately. Keep
  the process handle or remote run ID and wait on that specific job. A
  timeout reading its status calls for another read of the same job. Check
  what happened before retrying a write whose result is unclear.
- Start a long job, such as a model review, a build or a test suite, in a
  session you can read again, never with `&` or `nohup` from a shell
  that exits. Confirm it started before you wait on it. A job that dies
  with its shell loses its result without saying so.
- A checkout, clone, fetch or install still running after a few minutes
  gets diagnosed before you wait on it again. Look at its process and what
  it's writing, and check the machine's memory. Waiting on the same stuck
  job doesn't make it finish.
- Prefer completion notifications or the existing watcher. When polling is
  necessary, check within a minute near a decision and back off during known
  longer stages. Continue independent authorized work. Read CI and queue
  state from the service itself.
- For authorized handoffs, pass the scope, reviewed revision, original
  approval and remaining action. Confirm receipt before giving up ownership.
  Correct a rejected relay without asking Patrick for the same decision.
  With Codex, prefer the Codex app MCP tools for chat reads. If unavailable,
  use a working thread reader and check the live state before acting.
- Report failures by impact first. Distinguish a local failure, a blocked
  branch, a broken shared branch and a release failure. Say what is known,
  who owns recovery, the next check and what Patrick needs to decide.
  Raise a broken shared branch immediately, separately from routine updates.

### Verification and review

Before telling Patrick how a platform or service behaves, or drafting a request for someone to change one of its settings, confirm the behavior from the live setting, its documentation or a harmless test, and say what you couldn't confirm. Read a screenshot or settings page in full before saying which setting blocks something. This rule exists because an agent advised removing a review rule on the belief that code owner files enforced the same review, then had Patrick ask an admin for a bypass that the merge queue ignores. A single queue attempt would have shown it.

An error in the area you are changing is your bug until shown otherwise; find its cause instead of working around it by bumping versions or retrying.

A pending check is not a pass: report merge and CI results per job with their final state, and say "still running" for anything not finished.

A regression test counts only once you have seen it fail without the fix and pass with it.

A subagent's report of success is a claim: read its diff and rerun its checks before repeating the result.

A ready pull request is not an approved one: before recommending a merge or a merge order, check each pull request's review decision against the branch's required approvals. The author's own review comments don't count. Until a pull request has the approvals it needs, its next step is getting reviewed.

Model review on a pull request, such as Codex, is capped. After two rounds on one kind of finding, change the approach instead of patching again, and after three rounds that found something, stop requesting reviews. Readiness doesn't need a clean result. Fix the accepted P0–P2 findings, then settle each one that's left yourself. Fix it, defer it to a tracked issue, or dismiss it with a reason, then reply on its thread and resolve it, and tell Patrick afterward what you decided. Bring a P0 finding to him before acting on it. A fail-open finding, where a check passes after a failure, always gets fixed. The rule lives here because skill rules can drop out of a session's context when it's compacted.

Split a feature behind a flag into at most two pull requests: one for shared library components, then one for the product code that uses them. Fold review fixes into each one once, right before it lands, and restack once. A longer stack makes every fix rebuild every branch above it.

Local model review before a change is posted gets one budget for the whole change, however many pull requests it's split into: one pass per pull request, with the total time stated before it starts. The passes can run at the same time; that is one review helper run more than once, which needs no orchestration workflow. Settle what it finds as above. A minor finding never starts another round or a rebuild of a stack, and more passes run only when Patrick asks for them. This rule exists because a six-pull-request stack ran about ten review passes one after another, each followed by a fix and a rebase of every branch, and took hours after its design was already approved.

Before calling a pull request ready to post for approval or to queue, read its review state on its current head. Marking a pull request ready can start an automated model review, so wait until that review has finished on the head, and require that no review thread is open. Approvals that arrive automatically from a review channel don't show anyone read the change. Marking a draft ready for review needs no sign-off, because it only starts that review. Posting a pull request to a channel that approves automatically needs Patrick's sign-off, so send him the link and what to look at, and wait. A general go-ahead from him, such as "fine", "looks good" or "go ahead", signs off every pull request that the message he's answering asked him to sign off on. It counts as his review, his approval to post and his authorization to queue, without naming each pull request or using set words. A pull request that message only mentioned for context isn't signed off. His sign-off holds through later pushes you made that keep behavior the same, such as a rebase, a conflict resolution, a move into new file locations or a fix for a review bot's finding, and you tell him afterward what such a push changed. A push that changes behavior, or one someone else made, needs his sign-off again. Once he has signed off, queue the pull request yourself, pinned to the head you verified, as soon as it has its required approvals, its checks pass and no review thread is open. In that team repository, run the landing skill's queue checks right before every queue write, and queue only when they pass. Its merge queue now compiles the backend and type checks the frontend on the combined code, so a single pull request needs the merge-group simulation only when the skill's coverage check says the queue doesn't build every file it changes. Batches and pull requests that share a file or helper still get a simulation against the current base and the entries already in the queue. The queue runs no tests, so check the merge commit after it lands. Rebase the pull request when its base is stale. This rule exists because a pull request that deleted a shared module was queued without a simulation three minutes after another pull request that imported the module had merged, and the default branch stopped building. In that team repository, approvals come only from that channel. Never ask, or suggest asking, an individual teammate to review or approve one of Patrick's pull requests, including a teammate a code owner rule or ruleset names. When the channel's approvals don't unblock a pull request, report which rule blocks it and what would change the rule, and let Patrick decide. This rule exists because an agent recommended asking a teammate to approve a stack after a new ruleset blocked it, although Patrick's pull requests never need a teammate's approval. These sign-off rules apply only to the team repository whose approvals come from that channel. In repositories Patrick owns, listed in `~/.codex/local/pr-links.md`, a push or merge that the task authorizes needs no review or sign-off from him first.

Answer every review comment on the pull request itself, by a fix or a reply, then resolve the thread. An answer given only in chat leaves the thread open for everyone else.

When you watch pull requests for approvals, report every new review and comment too, and read each one before reporting the pull request as approved.

When a pull request template asks for a release backport decision, Patrick's standing decision is no backport. Tick the do-not-backport option with the reason "Not needed in the current release" and record it as his approved decision, unless he asks for a backport on that pull request. Leaving both options empty can let repository automation open backport pull requests nobody wanted.

## CI time you add

When a change adds a CI step or job, changes when one runs, or adds tests to a suite that gates merges, measure its cost before calling the work done. Record its wall time when it runs, whether it becomes the last job before the required check, and how often it will run on pull requests and the default branch. Check the skip condition on a change that should not trigger it, because a skip that never fires charges every pipeline. Put those numbers in the pull request.

A gating suite that grows with each feature needs a time limit that fails the change pushing it over, so the cost lands on the pull request that adds it. Read `~/.codex/local/ci-timing.md` when it exists for repository-specific measurement commands.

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

## Project product writing

- Before drafting or editing issue-tracker or knowledge-base content, follow the consuming project's writing instructions and required skills. Keep organization-specific routing in that project.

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

## Check capabilities before claiming an access gap

Before saying a service is unreachable, falling back to a browser, or asking
Patrick for access, check in this order: (1) search the full tool catalog,
including deferred tools, for the service name; (2) look for an installed skill
whose description matches the task; (3) run the service's own CLI auth check,
such as `gh auth status` or `circleci auth me`; (4) read the tooling index at
the top of `~/.codex/local/account-notes.md`. Report a gap only after all four
miss, and name what you checked. A missing environment token or config file is
not a gap: CLIs often keep credentials in the system keychain.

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
