# Changelog

All notable changes to the shared agent-tooling setup are documented here. The repository follows
[Semantic Versioning](https://semver.org/spec/v2.0.0.html); individual plugins may keep an independent manifest
version when compatibility requires it.

## [Unreleased]

### Documentation

- Say to ask Tailscale for a machine's name instead of writing it into files.

- Say what to do when a check or size limit fails, so content isn't cut just to pass.

- List what a Cloud chat can do without asking and what it always asks for, and how to stop one fully.

- Give every Cloud chat the same short start note and print its rules from one file. A chat started from an old copy of
  the note fails its first step and says so.

- Keep one copy of each rule, list and script, and check any copy that can't be avoided.

- Say that a Cloud environment should attach repositories from one GitHub account, why gh fails otherwise,
  and how to read a private one from the Mini instead.

- Say that a private repository needs the full `.git` address in a Cloud setup, and how **Continue setup** behaves.

- Say that a Cloud environment missing from the new-chat list is an OpenAI bug, how to start a chat in
  one anyway, and which reports are being watched.

- Say how Cloud chats get shared instructions, which ways of starting one are covered, and how to
  check it again.

- Research and cite sources before recommending something to Patrick, as well as in what gets
  written down.

- Say where each kind of rule, note, skill and setting lives, how other devices get it, and that a
  change records where it was checked.

- Explain what closes a linked Linear ticket on merge, reopen one that closed early, and keep
  In Review for work that is ready for Patrick.

- Finish automated reviews before asking Patrick to approve a pull request, and test every
  option a change removes before saying nobody is affected.

- Add a guide for long work and other sessions. It covers estimates, updates, how often to
  check a session and where to keep its current instructions.

- Add a guide for work that spans several tickets, chats or stacked pull requests. It covers
  who coordinates, writes and lands, and what belongs in one chat.

- Cite the source and the date checked when outside guidance shapes a rule.

- Bring Patrick one decision at a time, and show real screenshots of the app when a
  decision is about how something looks.

- Check linked Linear issues and projects at delivery. Keep work open when a
  release or verification step remains and read back approved status changes.
  Cloud setup now includes the Linear skill this handoff uses.

- Check project and team skills alongside everyday skills in fresh Cloud chats.
  Document how to verify Mini messaging without sending a test message.

### Removed

- Removed the motion review hook. After every animation edit it told agents to run `review-animations`, and in Claude to
  ask for it. Setup also takes it out of Codex and Claude settings that still have it. The hook file
  stays for now and does nothing, because chats that were already open still call it.
- New projects no longer list the Cloud Environment plugin, which only helps on Codex's cloud machines, or the account's
  copy of Visualize, which repeats the one in the app. The Data plugin is uninstalled (PAT-490).
- Removed the catalog page, its generator and its npm packages. `python3 scripts/project_skills.py show` lists what a
  project turns on (PAT-491).
- Removed the custom freshness, snapshot and ownership checks. `npx skills check` and the test suite cover the first two,
  and `npm run setup:check` now reports skill links that point at nothing (PAT-491).
- Removed five skills: `animate-expo`, `animation-vocabulary`, `ast-grep`, `emil-design-eng` and
  `vercel-composition-patterns`. The Expo plugin has nearly the same skill as `animate-expo`. The others
  overlap with skills that stay, or cover tools and advice no project needs (PAT-486).

### Fixed

- The Mac setup check finishes when OpenAI's plugin catalog doesn't answer, names a plugin list that hangs, and accepts
  any working copy of a pinned MCP command.

- Let a Cloud chat name itself. It has no tool for that, so `scripts/cloud-name-chat.sh` asks the Mini. The working
  agreement no longer mentions the scheduled title check, which was retired on December 29.

- Give a Cloud chat the skills its project lists, from the same list a Mac uses. Before, each environment had its own
  script, and the check only looked for what that script had installed. Now it names any listed skill that's missing,
  and an environment with no list is a problem. Changing the list no longer needs a new publish.

- List the installed skills at the start of a Cloud chat and name any that are missing. Chats started from the
  command line weren't told about them, so they didn't use them.

- Add `scripts/cloud-tools-path.sh`, which makes new shells in a Cloud chat use the project's pinned
  Node. Five environments had other pins but were running the Cloud image's version.

- Startup checks now cover only the current project. Changes to personal skills go
  through the weekly update job so they no longer interrupt unrelated chats.
- The project skills check reads the new skills-lock.json format, which records an exact commit for each skill. Before,
  it would have called every skill in a converted project edited (PAT-489).
- The MCP startup hook gives Apple projects a complete MobileBuildMCP block. The short one it suggested before stopped
  Codex from loading any settings on a machine without the global entry. It also flags a project whose block is
  incomplete or pins another version (PAT-499).
- The Codex setup check no longer reports plugins as off when it runs from a project whose list turns them off
  (PAT-498).
- Bootstrap no longer links skills that Codex loads from plugin groups, which would have loaded them in every
  project again. It refreshes the groups, and the setup check fails when a skill loads twice or a group is out of
  date (PAT-498).
- Installing or refreshing a Codex plugin no longer overrides a project that turns it off (PAT-498).
- New chats get the naming instructions on the first turn. Where the app supports it, the agent checks that
  the title stuck and retries once if the original automatic title remains. Titles you choose stay as written.
- The motion review hook no longer interrupts replies. A background agent's edits counted against the chat that started
  it, so unrelated replies were sent back. Agents still get the motion standards when they edit motion code.
- Bootstrap finds Apple's bundled skills anywhere in the Xcode app. Xcode 27.3 moved `xctrace` to another framework,
  so it was no longer linked and the setup check still passed. The check now fails when the installed Xcode doesn't
  ship a selected skill (PAT-463).
- The motion review hook no longer starts a review when a patch only changes a PNG export's `scale` inside a
  `.render({...})` call with `format: "png"`. Other motion on the same line still counts (PAT-458).
- **This Mac** keeps the last complete skill and plugin inventory when a refresh stalls or returns
  incomplete data. It shows the affected source, the last successful refresh and how to retry.
  Snapshot coverage includes counts and timings for each source.

- `npm run lint:claude` checks the shared instructions again. ClaudeLint 0.10.0 found no files in this repository and
  reported success, and 0.13.0 checks `AGENTS.md`. File references in it are no longer checked, since they name
  paths in other repositories.
- The memory pressure hook now also runs after shell commands, so a chat that is already working learns about a
  memory alert. It speaks once per alert in each chat and again every 15 minutes while the alert lasts. Before, the
  hook spoke only when a chat started, and on December 17 an alert went unread for 30 minutes while one chat kept
  adding load until the machine stopped responding.
- The motion review hook now checks each edited file separately. Writing a Markdown tracker or mentioning a
  transition in patch context no longer triggers a review. Unrelated replies no longer get a motion disclaimer.
- The MCP session-start hook warns when a repository's `.codex/config.toml` switches a managed server on but
  Codex ignores it because the folder isn't trusted. Trust on a parent folder doesn't carry over, so the switch had
  been failing silently and the hook told agents to add a switch that was already there.
- The Codex configurator now pins each bare MCP command, such as MobileBuildMCP's `npx`, to the absolute path it
  resolves and leads the server's PATH with that directory. The desktop app starts servers without the shell's nvm
  PATH, so MobileBuildMCP had failed with "No such file or directory" in every desktop thread since the move to
  2.7.1, and agents fell back to raw `xcodebuild` without noticing.
- MCP authentication checks now follow Cloudflare's single `cloudflare` server, replacing checks for five retired
  endpoints that incorrectly reported a valid plugin installation as missing.
- Updated the two job-resource tool names in the CircleCI MCP allowlist to the hyphenated names exposed by
  CircleCI CLI 1.14, preserving resource-usage access.

### Added

- On a machine with the memory guard, full test runs, type checks, lint and builds join its waiting line by themselves.

- Keep each Mac's shared rules and private notes current at the start of a chat, and name installed
  skills that are old. A checkout with work in it is left alone and reported. Run
  `npm run bootstrap`, then approve the new check in `/hooks`.

- `scripts/cloud-update.sh` brings the checkouts in a new Cloud chat up to their latest default branch. Published
  environments open with older code (PAT-555).
- Cloud setup links `mini-ssh` for SSH access to the Mini through the private TCP proxy.
  It uses the personal vault at runtime and pins the server key.
- Added an [iOS Cloud runbook](global/reference/codex-cloud.md) for private recordings, app skills
  and recovery when a new task starts with older files or a missing preview compiler.
  It covers verifying a populated screen, taking control of a live preview and diagnosing
  file limits or missing Apple frameworks. It also explains how to record the preview tab
  continuously and check for missing motion or differences in system icons.
  The startup command links selected project skills and installs the pinned Linux tools.
- The shared agreement now covers enabling unrestricted internet access, private preview ports and development tools
  as needed in any Codex Cloud environment. Required confirmations still apply.
- Added `plan-linear-work` from Patrick Skills 3.10.0. The shared instructions point to it and to a private file of
  Linear rules (PAT-538).
- Added a shared iPhone Duo guide with layout rules, test steps, App Store dates and what shipping apps do on Duo.
- The project skills check in CI fails when a pull request makes a skill list longer than the 40,000 characters Codex
  allows. A project can raise its own limit with a reason (PAT-490).
- `scripts/skill_sizes.py report` also measures the most Codex allows, so the weekly report can say when that changes
  (PAT-490).
- Added the Resend and Railway plugins for Codex. They're installed but off, and load only in a project whose list
  turns them on. `config/codex-project-plugins.txt` names plugins that work this way (PAT-485).
- `scripts/project_skills.py` suggests a project's skills and plugins from its stack and saves the list in its
  `.codex/config.toml`. A startup hook says when something on the list is missing, an installed skill was edited,
  or the project has no list. The `actions/project-skills` action runs the check in CI (PAT-497, PAT-498).
- `bash scripts/bootstrap.sh --cloud` gives a Codex Cloud environment the shared instructions and every skill that
  doesn't need a Mac. The instructions now say which rules to skip on a cloud machine. Add skills from another checkout
  by passing their folders (PAT-461).
- The maintenance guide has one update path for skills that several apps lock from the same source, with a command that
  compares their hashes. It also explains how to remove the duplicate `swift-testing-pro` listing (PAT-445).
- The catalog links each selected upstream skill to a verified commit instead of the moving default branch, and shows
  that commit in its details. **This Mac** also names the owner and source of user skills linked from other
  checkouts or Xcode. Links fall back to the default branch when a skill's lock hash changes (PAT-444).
- Added Emil Kowalski's `ui-research` for requested UI research. It can draw on Mobbin references and leaves
  runnable comparisons to `code-native-ui-ideation`.
- Setup registers `global/hooks/memory_pressure_check.py` as a Codex `SessionStart` hook. When the machine's memory
  guard reports swap above its alert threshold, the agent learns which heavy jobs are running and how to run its own
  through the shared limit. The hook also lists dev servers already running from the session's checkout so the agent
  can reuse one. Machines without the memory guard see nothing.
- The working agreement says to run full type checks, typed lint, full test suites and large builds through the
  machine's heavy-job command, which runs two at a time and one while memory is short.
- The working agreement says to start each preview through the machine's preview command, stop it when its work is
  done and mark any server that has to outlive a day with the machine's keep command. Dev servers left running by
  finished chats held most of the memory when a 24 GB Mac ran out of swap on December 15. A machine-local scheduled
  cleanup now stops servers that have run from a temporary checkout for more than a day.
- Setup registers `global/hooks/mcp_startup_check.py` as a Codex `SessionStart` hook. When a managed MCP server last
  failed to start, the agent gets the error in its context instead of silently missing the server's tools.
- MobileBuildMCP enables its `xcode-ide` workflow, so Xcode's own MCP tools (previews, documentation search, test
  plans, build settings, string catalogs, Organizer data) are reachable through `xcode_ide_list_tools` and
  `xcode_ide_call_tool`. A direct `xcrun mcpbridge` registration fails in Codex, so its manifest entry is disabled.
- Setup registers `global/hooks/motion_review.py` for Codex and Claude. After an edit that changes motion code it puts
  the motion standards in the agent's context, and it sends back a reply that reports motion work without a
  `review-animations` pass. The global motion rule now also says that copied or kept motion gets the same review and
  that replies show the review's findings table. In Claude, where `review-animations` is user-invocable only, the rule and
  the hook ask Patrick to run `/review-animations` instead.
- Bootstrap links five Apple skills bundled with Xcode into the Codex and Claude skill folders, so they work outside
  Xcode: `app-resizability` (resizable windows and the foldable iPhone Duo), `swiftui-whats-new-27`,
  `app-intents-whats-new-27`, `app-intents-specialist` and `xctrace`. Bootstrap copies them from the installed
  Xcode into `~/.agents/xcode-skills`, nothing from Xcode is committed, and the yearly "what's new" skills follow the
  newest release Xcode ships. After an Xcode update, the setup check and the skill ownership audit say to rerun
  bootstrap.
- Added `scripts/update_skill_locks.py` (`npm run skills:update-all`). It updates every listed repository's locked
  skills monthly with one pull request each, and sets a pull request to auto-merge only when each changed skill is
  Markdown-only, adds no URLs or shell commands, and changed upstream at least seven days earlier.
- Locked skill updates now also wait for review when a `SKILL.md` changes its `name`, `description` or permission
  fields, when they add lines to Python, Ruby, PowerShell, AppleScript or unlabeled code blocks, or when a small
  model reading the diff finds something new the skill tells an agent to do. A failed or unclear model review
  waits for review too. The model gets the diff in a Responses API request with no tools, and only its yes-or-no
  answer is kept.
- `npm run skills:check` names a newer release for skills pinned to a version, and runs in repositories that have
  no catalog directory.

### Changed

- Cloud setup distinguishes skills outside the project's enabled groups from shared rules
  that name an unknown skill. With a complete catalog, an unknown name stops setup before
  it changes any links. Older lists keep the original message.

- Switched the animation skills to their new versions, because the author merged them on 2026-12-25 and stopped updating
  the old ones. `animate` is now `emil-design-eng`, which comes back after PAT-486 removed it. `review-animations`,
  `animation-performance`, `find-animation-opportunities` and `remove-animations` are now ways to use
  `improve-animations`. Agents may run the review themselves, so setup drops the Claude setting that hid it.
- Updated `apple-design`, `break-ui`, `choreograph`, `gestures` and `mobile-native`, which named the old skills.
- Updated Patrick Skills to 3.12.0. The Linear skill verifies release and acceptance evidence before closing an
  issue or project. The other 16 installed skills have the same content.
- Load the Firebase, Cloudflare, Expo, Vercel and OpenAI developers plugins only in projects that list them. Elsewhere they crowded the skill list, and Codex cut every description to about 50 characters. To turn one on, run `python3 scripts/project_skills.py write <project> --with <plugin>`.
- `skills-lock.json` uses the version 2 format, which records an exact commit for each skill. No skill content
  changed (PAT-489).
- The weekly skill update uses Skills CLI 1.12.2 to find, install and verify changes, and needs the version 2 lock
  format. It keeps the seven-day wait, the review rules and the pull requests. It now stops when anything else in the
  repository changed, or when a locked skill was edited by hand (PAT-489).
- Added a shared checklist for creating and updating Codex Cloud environments. It covers
  when to publish, how to verify everyday skills in a new chat and how to preserve iOS previews.
- Updated Patrick Skills to 3.11.0. New repositories get `PRODUCT.md`, `DESIGN.md` and a threat model when each one
  applies (PAT-548).
- Codex Cloud setup links only the five everyday skills in `config/cloud-skills.txt`. Before, it linked every skill
  that didn't need a Mac (PAT-488).
- Updated Patrick Skills to 3.9.1. `bootstrap-repository` suggests skills and plugins for a new repository, and
  `code-native-ui-ideation` has agents check every option before sharing it (PAT-497).
- The shared working agreement went from 403 lines to about 90. Procedures moved word for word to `global/reference/`, which
  bootstrap links to `~/.codex/reference`, and agents open one only when its task comes up. CI now runs ClaudeLint and fails
  when `global/AGENTS.md` reaches 8,000 characters. Run `npm run bootstrap` on each machine to add the link.
- The working agreement gives agents standing permission to add and update unit tests in any repository. They no longer
  ask first, including where a repository allows new unit tests only on request.
- `claude-code-lint` is upgraded from 0.13.0 to 0.18.0, which adds checks for Codex hooks, inline hooks and MCP
  servers in `.codex/config.toml`, scripts in a skill's `scripts/` folder, and cache fixes for added and
  referenced files. `npm run lint:claude` still checks the two `AGENTS.md` files and reports nothing new.
- The repository's root `AGENTS.md` is now its own short guide instead of a link to `global/AGENTS.md`. Codex
  loads the shared agreement as global instructions in every repository, so inside agent-tooling it loaded twice
  and cut off the second copy at its 32 KiB project budget. The root file keeps the Code Review Rules that Codex's
  GitHub reviewer reads. The shared agreement stays at 37,169 bytes: the sections still in it apply to every task,
  so they stay in `AGENTS.md`.
- The UI ideation, motion, Apple build and color rules moved out of the shared `AGENTS.md` into the
  `ui-ideation-rules`, `motion-workflow`, `apple-build-evidence` and `color-theme-changes` skills in the private
  personal-workflows repository. Their text is unchanged. Each section now holds one line saying when to load its
  skill, and the Production and Hardening modes sit under "Choose the lightest useful mode" again. The file drops from
  46,886 to 37,169 bytes, under ClaudeLint's 40,000-character limit but still over Codex's 32 KiB. The Firebase rules
  stay because they're a safety boundary.
- The team repository's queue rule no longer asks for a merge-group simulation before every single pull request. Its
  merge queue now compiles the backend and type checks the frontend on the combined code, so a single pull request
  simulates only when the landing skill's coverage check says the queue doesn't build every file it changes. Batches
  and pull requests that share a file or helper still simulate, and the merge commit is still checked after it lands
  because the queue runs no tests.
- Installed Patrick Skills v3.8.2 with Skills CLI 1.7.4. The fourteen managed Patrick skills move from v3.6.0, and
  their snapshots no longer carry `evals/` folders, because v3.7.1 keeps evals in the source repository. Two skills
  join the managed set. `compare-ui-pixels` checks exact pixel parity between UI screenshots. `hunt-bug-classes`
  hunts a codebase for hidden bugs one kind at a time, from Charlie Cheever's list, and is selected while still a
  pilot because Patrick asked for it. The other four pilot skills stay unselected.

- Patrick Skills are installed from v3.6.0. `feature-delivery`'s staged rollout reference now covers when to
  propose a temporary release gate, gating at the entry point, stating what each change does with the gate off, and
  treating turning a gate on and removing it as separate gates. The other Patrick skills are unchanged.
- MobileBuildMCP is disabled globally and switched on per Apple repository with `[mcp_servers.mobilebuildmcp]`
  `enabled = true` in its `.codex/config.toml`. It had been starting two processes in every Codex thread on the machine.
  The session-start hook only checks servers that are on for the session's project, read from Codex's own effective
  config (`codex mcp list --json`), tells agents in an Xcode repository without the switch how to add it when the
  session needs Apple tooling, streams and filters log lines before parsing (about 0.6 s per session start instead of
  2 s), and no longer needs `tomllib`.

- Node.js 26.13 is the default development and release baseline. Node.js 24.19 and later 24.x versions remain
  supported; the required `ci` job verifies both Node.js versions with separate dependency installations.
- Locked `ast-grep` and `technical-writer` as selected snapshots. Copies of them had been installed outside the lock.
- Setup no longer adds the `patrick-plugins` marketplace to Codex or Claude. Setup links Patrick's skills directly,
  so nothing was installed from it. Setup never removes marketplaces, so remove an existing registration once with
  `codex plugin marketplace remove patrick-plugins` and `claude plugin marketplace remove patrick-plugins`.
- Recorded the remaining unmanaged skills as removed in `inventory/skill-ownership.json`. Their copies are retired
  from the user skill folders.
- Moved from XcodeBuildMCP 2.7.0 to MobileBuildMCP 2.7.1, the same project under its new name. The `mobilebuildmcp`
  skill replaces `xcodebuildmcp`, and the Codex MCP server is now `mobilebuildmcp` with `MOBILEBUILDMCP_*`
  environment variables. Its `env` and `testRunnerEnv` tool inputs now take arrays of `{ "key", "value" }` entries.
  Setup adds the new server but doesn't remove the old one, so delete the `[mcp_servers.xcodebuildmcp]` table from
  `~/.codex/config.toml` once, then start a new task.

## [0.10.0] - 2026-11-26

### Added

- Adopted six more of Emil Kowalski's skills as locked snapshots: `choreograph` (coordinating several elements that
  animate together), `gestures` (drag, swipe and sheet interactions), `remove-animations` (subtracting motion an
  interface doesn't need), `break-ui` (stress-testing a component with worst-case data), `mobile-native` (making a
  web app feel native on a phone) and `learn-taste` (turning design corrections into rules, explicit invocation
  only). The updated skills link to `choreograph` and `gestures`, so they arrive together.
- Added `global/hooks/pr_link_check.py`, a `Stop` hook that setup registers for Claude and Codex. It sends a reply
  back once when it mentions a pull request without the link pair the global `AGENTS.md` now requires for every
  mention.
- Added a security threat model in `docs/security/threat-model.md`. It names the repository's protected assets, entry
  points, and trust boundaries, then the principal threats (supply-chain compromise, authority expansion, disclosure or
  unintended writes, and CI or release tampering) with the controls each requires, review priorities, and the
  assumptions that remain unconfirmed.

### Changed

- Updated Emil Kowalski's ten existing snapshots to upstream `0f2e23b`. The update corrects Motion shorthand
  guidance (`x`/`y`/`scale` are hardware accelerated from Motion 14.2; older versions still need the full
  `transform` string), narrows the composite-only tier to `transform` and `opacity`, documents duration
  exceptions for modals, drawers, sheets and toasts, and fixes the reduced-motion, Reanimated, Haptics and spring
  examples.
- The push scope hook now applies its two-level stack limit when a pull request is created or rebased onto another
  branch (`gh pr create`, including its `gh-merge-base` default when `--base` is omitted, or `gh pr edit` with
  `--base`), in the repository the command targets, including one chosen with `-R`, instead of on every push. An
  existing stack can be
  updated while its lower pull requests land, so carried review fixes are no longer stranded behind the limit, and a
  new pull request still can't deepen a stack past two. The guarded-area checks still run on every push.
- The global working agreement checks checkout guidance and resolved skill
  sources before loading repository-local skills, preserves edits during
  cleanup, and requires a fresh catalog check after installation changes.
- The global `AGENTS.md` now states the pull request link pair itself instead of pointing at a private note: every
  mention, including passing ones, links GitHub and, where indexed, Linear review.
- Updated all fourteen Patrick-owned skill provenance locks to `pdugan20/skills` v3.5.0 and refreshed the catalog.
  v3.5.0 adds isolated and harder evals for `feature-spike`, including eval fixtures inside its snapshot, and
  reviewed trust exceptions; the four new pilot skills stay unselected. Skill snapshot `.env` fixtures are now
  committed so locked hashes match fresh clones.
- `lint:claude` no longer runs `claudelint validate-skills --path .agents/skills`. The linter ignores `--path`, and
  `.claudelintignore` excludes the snapshot directories, so the step validated nothing and a broken skill passed it. Skill
  content is validated where it is authored, and the snapshot hash check confirms locked snapshots are unmodified.
- Shared instructions and the `AGENTS.md` context hook now say that Claude Code reads a subdirectory's `AGENTS.md`
  as it opens files there when native loading applies, so nested instructions need no `CLAUDE.md` shim. Codex still
  loads only the files from the project root down to its working directory.
- Updated four third-party snapshots after reviewing their upstream diffs. `shadcn` moves to upstream `4233ed1`,
  which adds a DESIGN.md design-system workflow and `Trace` guidance for assistant activity. `stageshow` moves to
  release 1.1.1 (`299140f`), with new `Button`, `Card`, `Divider` and `Draft` kit parts and stricter filming
  checks. `playwright-best-practices` follows its default branch, with a rewritten coverage guide and corrected
  examples. `swiftui-pro` moves to upstream `f2920b6`, which corrects three examples and drops the nested duplicate
  skill.
- Bootstrap no longer disables a nested `swiftui-pro` copy, setup checks no longer expect that override, and
  repository policy now fails when any locked snapshot contains a nested skill. The `swiftui-pro` hash exception is
  gone because its lock hash recomputes from the installed files.
- Shared instructions now count a regression test only once it has failed without the fix and passed with it, and
  treat a subagent's report of success as a claim to check against its diff.

### Removed

- Removed the configured Superpowers plugin from the Codex and Claude selections, with its fork pin
  (`config/superpowers.json`), the weekly upstream check workflow, `npm run superpowers:check` and the policy that
  required the fork. Its strict workflows were already explicit-only here, and the shared
  instructions now state the opt-in rule for strict workflows without naming a plugin. Setup checks fail while any
  Superpowers plugin is still enabled, and Claude configuration removes the fork's `enabledPlugins` entry. Setup
  never uninstalls plugins, so remove the plugin and its marketplace once on each machine that had it; see
  [maintenance](docs/maintenance.md#remove-the-retired-superpowers-plugin).
- Removed the three MapLibre snapshots (`maplibre-cartography`, `maplibre-source-wiring` and
  `maplibre-terrain-rendering`). No personal project uses MapLibre, and the skills cross-link four siblings that
  were never selected here. A project that needs them should lock the full set itself.
- Removed the shared instruction that split planning work between Superpowers and the `mattpocock/skills` planning
  set. The set is project-scoped, so its routing belongs in the repository that installs it.

### Upgrade notes

Pull the repository, run `npm ci` and `npm run bootstrap`, then start new Codex tasks. Remove the retired
Superpowers plugin once on each machine with the commands in
[maintenance](docs/maintenance.md#remove-the-retired-superpowers-plugin); `npm run setup:check` fails until no
Superpowers plugin is enabled. Bootstrap does not prune links, so delete the `maplibre-cartography`,
`maplibre-source-wiring` and `maplibre-terrain-rendering` links that now dangle under `~/.agents/skills`. Codex runs
the new pull request link hook after you trust its definition in `/hooks`. If you use Claude Code, run
`npm run bootstrap:claude` as well and delete the same three links from its skills directory.

## [0.9.0] - 2026-10-31

### Added

- `npm run verify` now checks that every skill snapshot still produces its `skills-lock.json` hash, so an edit that
  did not come from a Skills CLI install fails CI. Three skills whose locked hash covers upstream files the install
  leaves out or materializes are pinned in `config/skill-snapshot-hashes.json` by their installed tree hash instead.
  `find-skills` and `vercel-composition-patterns` were reinstalled at their locked commits to refresh stale lock hashes.
- Adopted Benji Taylor's `stageshow` as a shared snapshot pinned to upstream commit `8020574`. It builds faux
  product UI for marketing stills, feature cards, bento grids and cursor demos in React, and films the result for
  review. Shared instructions now direct agents to copy a skill's kit or examples into the target project and work
  there, never inside the installed skill folder.
- Shared instructions now require checking the tool catalog, installed skills, the service's CLI auth and the private
  tooling index before reporting that a service is unreachable.
- Added an agent push scope hook for Claude and Codex shell tools. Before an agent pushes, it compares the branch
  with its pull request base or the default branch and refuses undeclared CI configuration, buildkit,
  `ci-tool-versions.env` and `package.json` script changes, and stacks deeper than two pull requests. A branch
  declares intended changes with an `Agent-Scope:` line in a commit message or the pull request body. People
  running git in a terminal never reach it. Codex runs it after the definition is trusted in `/hooks`.
- Shared instructions now treat an error in the area being changed as the agent's own bug until shown otherwise.
- Shared instructions now report merge and CI results per job with their final state and call unfinished jobs
  still running, never passed.
- Adopted Emil Kowalski's `animation-performance` (frame budget, composite-only properties, diagnosing dropped
  frames) and `improve-animations` (codebase-wide motion audit and implementation plans) as shared snapshots.
- Adopted the MapLibre `maplibre-cartography`, `maplibre-source-wiring` and `maplibre-terrain-rendering` skills
  as locked upstream snapshots.
- Shared instructions now require a LAN preview URL, keep TanStack Query Devtools off in local previews, define the
  temporary checkout lifecycle, and present UI variants through an in-place toggle.
- Shared instructions now name new chats and sessions with short lowercase hyphenated slugs such as `sony-tv-polish`.

- Adopted Daniel Devesa Derksen-Staats's `ios-accessibility` as a shared snapshot. It covers VoiceOver, Dynamic Type,
  Voice Control, Switch Control, Full Keyboard Access, and accessibility testing for SwiftUI and UIKit. The existing
  `accessibility` skill covers web content only.
- Documented where Apple platform skills belong: global when most Swift apps benefit, locked in an app repository when
  only that app uses the framework or an app ADR overrides the skill's defaults.
- Recorded why Claude still lists a duplicate `swiftui-pro:swiftui-pro` entry, with the measured settings that do not
  remove it.
- Added a Claude `SessionStart` hook that supplies a repository's `AGENTS.md` when no `CLAUDE.md` loads it, from the
  repository root down to the working directory. Bootstrap installs it, and repositories no longer need `CLAUDE.md`
  or hidden `CLAUDE.local.md` shims. The hook skips nested files below the working directory and never fails a session.
- Adopted Emil Kowalski's `animate` and Vercel's `vercel-react-best-practices` as shared snapshots, so web motion
  implementation and React performance guidance come from this inventory rather than a product plugin or another
  repository's install.

- Adopted the official shadcn skill into the shared inventory at its existing verified commit, with runtime links and freshness tracking.

- Added locked accessibility, React composition and Playwright best-practice skills for shared frontend work.
- Added read-only skill source comparisons, machine-local freshness reports and catalog provenance details,
  including declared refs, CLI content hashes and last source-check status.

- Added Emil Kowalski's `animate-expo` as a shared Skills CLI snapshot for Expo and React Native motion,
  gestures, haptics, transitions, reduced motion, and UI-thread performance guidance.
- Added a Codex-first XcodeBuildMCP v2.7.0 pilot with its official upstream skill, exact managed MCP configuration,
  setup drift checks, and runtime-auth inventory coverage.
- Added `tune-mobile-client-performance` from Patrick Skills v3.2.0 as a shared exact-tag snapshot for causal
  SwiftUI, Swift, React Native, and Expo performance diagnosis and tuning.
- Added `integrate-app-intents` from Patrick Skills v3.2.0 as a shared exact-tag snapshot for architecture-preserving
  Siri, Shortcuts, Spotlight, widget, control, App Schema, and AppIntentsTesting integration.
- Added `run-remote-dev-server` from Patrick Skills v3.4.0 as a shared exact-tag snapshot for persistent,
  localhost-bound development servers exposed privately through Tailscale Serve.

### Changed

- `claude-code-lint` is upgraded from 0.7.1 to 0.10.0, which resolves `zod` 4.6.7 and clears its `npm audit` advisory.
- The ownership inventory records `axiom-macos` as locked project-scoped in the Halfway repository at `v27.6.1`, with a
  new `project-lock-in-consumer-repository` evidence level for skills a consuming repository locks itself.
- Development tooling now resolves `js-yaml` 4.3.2 and 5.5.0 and `brace-expansion` 5.0.12, clearing their Dependabot
  advisories.
- `markdownlint-cli` is upgraded to 0.50.0, which brings `markdown-it` 15.0.3 and `smol-toml` 1.9.1 and clears their
  Dependabot advisories. Its `markdownlint` 0.42.0 pins `re2js` 2.8.6, so a scoped `overrides` entry moves that copy to the
  patched 2.8 line until `markdownlint` releases with a fixed pin.
- Renovate no longer updates dependencies inside skill snapshots under `.agents/skills/`. It had auto-merged a
  `playwright-core` bump into Stageshow's vendored `package.json`, editing a snapshot that must match its locked
  upstream commit. That change is reverted; Skills CLI remains the only updater for snapshots.
- The agent push scope hook no longer treats `scripts` in a vendored skill snapshot's `package.json` under
  `.agents/skills/` as a package-script change, so adopting a skill that ships its own package needs no
  `Agent-Scope` declaration. The other guards are unchanged, including buildkit and tool-version files inside a
  snapshot.
- The CircleCI MCP server is managed with a read-only tool allowlist, and managed MCP servers can pin
  `enabled_tools` or `disabled_tools`.
- Preview verification authorization follows the user's request rather than requiring a
  deployment label. Automatic CI grants no additional write authority; narrower user limits
  still apply, and preview evidence requires the final revision and applied configuration.
- Plugin refresh preserves unselected installations and limits marketplace updates to selected names.
- The local catalog observes external user skills, resolved-source ownership, configuration counts, and unavailable
  CLI inventory notices. Invocation labels distinguish Codex and Claude defaults from observed local overrides.
- Setup, bootstrap, and setup checks now default to Codex. Explicit `setup:claude`, `bootstrap:claude`, and
  `setup:check:claude` commands configure the optional Claude Code harness independently.
- Setup preserves extra skills, installed plugins, marketplaces, and unrelated provider configuration. Conflicting
  instruction or skill paths stop bootstrap without replacement; plugin retirement remains separate maintenance.
- Shortened the README and updated Codex configuration, discovery, plugin, and ownership documentation.

- Updated Emil Kowalski's `animate-expo`, `animation-vocabulary`, `apple-design`, `emil-design-eng`,
  `find-animation-opportunities`, `pick-ui-library` and `review-animations` snapshots to the current upstream.
- Documented that Codex treats its session skill catalog as authoritative, so Claude's
  `disable-model-invocation` frontmatter is not a Codex block.
- Updated SwiftUI Pro to Paul Hudson's 2.0.0 at upstream commit
  `f9800713b24580bc444931949aad4519128605e8`, preserving the official Skills CLI snapshot and Claude wrapper.
  Adds localization, adaptive layouts, and opt-in deep performance guidance; preserves existing deployment targets,
  requested scope, and binding behavior. Retained the upstream MIT notice and refreshed the catalog provenance.
- Documented the combined Apple workflow: XcodeBuildMCP for structured builds, Simulator actions, logs, and LLDB;
  computer use for visual and perceptual inspection; and Instruments or `xctrace` for performance attribution.
- Updated all thirteen Patrick-owned skill provenance locks to `pdugan20/skills` v3.3.0 and refreshed the catalog.
  v3.3.0 makes `feature-delivery` confirm requested capabilities before it selects an execution mode and adds
  trust boundaries to `feature-spike`, `bootstrap-repository`, and `review-mintlify-docs`.
- Updated all fourteen Patrick-owned skill provenance locks to `pdugan20/skills` v3.4.0 and refreshed the catalog.

### Upgrade notes

Pull the repository, run `npm ci` and `npm run bootstrap`, then start new Codex tasks. Bootstrap links the new and
updated skill snapshots, including Stageshow, and registers the agent push scope hook; Codex runs it after you trust the
definition in `/hooks`. If you use Claude Code, run `npm run bootstrap:claude` as well.

## [0.8.0] - 2026-07-31

### Added

- Added `bootstrap-repository` as a shared Skills CLI snapshot for Codex and
  Claude Code.

### Changed

- Updated all eleven Patrick-owned skill snapshots and provenance locks to
  `pdugan20/skills` v3.0.0 and aligned setup with Patrick Plugins v3.4.0.
- Updated the shared production instructions, Claude routing overrides,
  catalog, and setup cleanup for the current skill collection.

### Removed

- Removed the retired `production-hardening` snapshot, compatibility link, and
  invocation override.

### Upgrade notes

Pull the repository and run `npm run setup`, then start new Codex and Claude
Code tasks. Setup removes any remaining `production-hardening` runtime link,
loads the v3.0.0 skill snapshots, and refreshes Patrick Plugins v3.4.0.

## [0.7.0] - 2026-07-31

### Added

- Added `feature-spike`, `analyze-ui-video`, `align-ui-to-design-system`, and
  `audit-design-system-health` as shared Skills CLI snapshots for Codex and
  Claude Code.

### Changed

- Updated all eleven Patrick-owned skill snapshots and provenance locks to
  `pdugan20/skills` v2.4.0, including the expanded `feature-delivery` and
  design-system-distance support in `code-native-ui-ideation`.
- Updated catalog counts, source links, invocation-policy checks, and
  terminology for the complete eighteen-skill inventory.

### Upgrade notes

Pull the repository and run `npm run setup`, then start new Codex and Claude
Code tasks so both runtimes load the v2.4.0 skill snapshots and Patrick Plugins
v3.3.0 marketplace catalog.

## [0.6.0] - 2026-07-30

### Changed

- Updated all seven Patrick-owned skill snapshots and provenance locks to `pdugan20/skills` v2.1.0.
- Added `scaffold-mintlify-site`, `review-mintlify-docs`, `generate-mintlify-reference`, and `write-mintlify-changelog` as shared Skills CLI snapshots for Codex and Claude Code.
- Removed `mintlify-docs@patrick-plugins` from both desired plugin sets while retaining Mintlify's official plugin for current product mechanics.
- Updated setup, refresh, verification, catalog, and authoring documentation for the combined skill collection.

### Upgrade notes

Pull the repository and run `npm run setup`. Setup links the four documentation skills into both runtimes and removes the retired `mintlify-docs@patrick-plugins` installation. Start new Codex and Claude Code tasks afterward.

## [0.5.0] - 2026-07-30

### Changed

- Migrated Patrick-owned skill provenance from `pdugan20/patrick-workflows` v1.1.0 to the canonical
  `pdugan20/skills` v2.0.0 release.
- Migrated Claude Code and Codex from the `patrick-tools` marketplace to `patrick-plugins` at `pdugan20/plugins`.
- Updated Mintlify Docs to 0.3.3 and documented the maintained third-party skill validator as an independent release
  gate.
- Updated the pinned ClaudeLint development dependency to 0.7.1 for the renamed marketplace guidance while keeping
  its role limited to shared configuration and plugin-specific checks.
- Updated the generated catalog, authoring guidance, setup scripts, and verification policy to use artifact-accurate
  skill and plugin terminology.

### Upgrade notes

Pull the repository and run `npm run setup`. The setup removes the retired `pdugan20-plugins` and `patrick-tools`
marketplaces and their old plugin IDs before registering `patrick-plugins`.

## [0.4.2] - 2026-07-30

### Changed

- Updated the three Patrick Workflows snapshots and provenance locks from v1.0.0 to v1.1.0.
- Adopted the expanded code-native UI ideation stage gate, shared comparison contract, platform guidance, evaluation
  fixtures, and explicit graduation cleanup boundary.
- Regenerated the catalog against the tagged v1.1.0 skill sources and descriptions.

### Upgrade notes

Pull the repository, run `npm run bootstrap`, and start new Claude Code and Codex tasks so they load the v1.1.0
workflow snapshots.

## [0.4.1] - 2026-07-30

### Fixed

- Retire the legacy personal plugin and marketplace before registering or updating `patrick-tools`, preventing the
  redirected repository from failing Codex marketplace upgrades with an identity mismatch.

## [0.4.0] - 2026-07-30

### Added

- Added an MIT license and standardized repository badges for CI, releases, Node.js support, and licensing.
- Added `npm run mcp:check` as a repeatable machine-local MCP authentication status check.
- Added canonical GitHub source links to catalog skill and plugin records wherever a public source exists.
- Documented that Claude's LSP plugins are runtime-specific, installed the TypeScript language-server prerequisite
  during new-machine setup, and added binary checks to setup verification.
- Added Emil Kowalski's upstream-managed `find-animation-opportunities` and `pick-ui-library` skills for both
  Codex and Claude Code.
- Documented the audited global-versus-project scope model, including the narrow project-pinned Apple reference
  profile.
- Added Typos spelling checks, zizmor workflow-security analysis, and scheduled Lychee link validation with pinned
  releases and documented adoption criteria.

### Changed

- Made the repository public, removed obsolete visibility language, and standardized documented operator commands on
  stable `npm run` entry points.
- Consolidated current documentation around architecture, maintenance, and authoring; removed completed migration
  ledgers and machine-specific task tracking from the maintained documentation set.
- Split Codex account-managed plugins from marketplace-installed plugins so setup no longer installs duplicate CLI
  copies of Figma, GitHub, or Vercel, and made the Plugins tab the documented authority for that managed layer.
- Audited every desired Codex plugin against its vendor source. Expo, Sentry, and Mintlify now use current
  vendor-backed Git marketplace packages; their superseded curated or pinned installs are removed during setup.
- Kept Figma, GitHub, and Vercel on Codex-curated packages where Codex-specific tool-schema adaptation or connected
  app capabilities outweigh the newer direct package.
- Added the current official Expo plugin to Claude's desired state so both runtimes use the same Expo source.
- Distinguished canonical management scope from effective runtime availability in the catalog and documentation;
  shared capabilities are now labeled “All repositories.”
- Documented the official skills CLI's current update and cross-agent frontmatter limitations so upstream snapshots
  remain updateable without hidden local forks.
- Removed Claude's always-on `explanatory-output-style` plugin from desired state because its SessionStart hook adds
  mandatory educational output and token overhead to every task.
- Added portable project-skill discovery to the local catalog snapshot with repository and availability filters;
  repository roots are supplied at runtime and never committed.
- Grouped equivalent Codex and Claude plugin packages into one catalog capability with per-runtime installation
  details, and made Claude setup honor the active `CLAUDE_CONFIG_DIR` profile.
- Reconciled Claude's enabled user-scoped plugins to the canonical manifest during setup and refresh by disabling,
  rather than uninstalling, undeclared plugins.
- Moved the three Patrick-owned workflows to the public, versioned `pdugan20/patrick-workflows` collection and now
  consume its v1.0.0 release through Skills CLI-managed snapshots and provenance hashes.
- Renamed the personal marketplace to `patrick-tools`, migrated both runtime plugin IDs, and now remove the retired
  marketplace registration during setup and refresh.
- Updated Mintlify Docs to v0.3.2 so both runtimes layer on Mintlify's current vendor-maintained plugin source.

### Security

- Added medium-or-higher GitHub Actions security enforcement and narrowed release and scheduled-workflow
  permissions based on the zizmor audit.

## [0.3.0] - 2026-07-28

### Added

- A generated browser catalog for searching and filtering canonical skills and plugins.
- Optional machine-local inventory snapshots that distinguish installed runtime state from Git-backed desired state.
- Catalog drift verification in the local and GitHub Actions repository gate.
- A thin, upstream-tracking Superpowers fork with policy tests and a weekly upstream-change monitor.
- Official `skills` CLI lockfile management for the four Emil Kowalski skills and Paul Hudson's `swiftui-pro`.
- Dual-runtime desired state for the shared `mintlify-docs` plugin.

### Changed

- Reworked the README into a concise repository landing page with standard navigation and commands.
- Standardized future repository releases on `vMAJOR.MINOR.PATCH` tags with curated changelog notes.
- Replaced the duplicated Patrick Delivery wrapper with the configured Superpowers plugin plus two clearly owned
  personal skills: `feature-delivery` and `production-hardening`.
- Made Superpowers planning, brainstorming, TDD, worktree, parallel-agent, and branch-finishing workflows
  explicit-only while keeping debugging, review, verification, and skill-authoring workflows available automatically.
- Removed Superpowers' automatic session router and browser-based visual option picker.
- Exercised the upstream-update path against a documentation-only Superpowers change and advanced the configured
  fork baseline to `6.2.0-config.2`.
- Made new-machine setup and migration auditing independent of a username or fixed checkout directory.
- Reduced `skills/` to the three workflows maintained in this repository; third-party snapshots now live under
  `.agents/skills/` with their original source and creator shown in the catalog.
- Added source-lock and compatibility-link validation so copied or silently diverged upstream skills fail CI.

## [0.2.0] - 2026-07-27

### Added

- One canonical `AGENTS.md` working agreement shared by Codex and Claude Code.
- Portable personal skills for SwiftUI, Apple-style design, motion review, and code-native UI ideation.
- Patrick Delivery workflows for proportional feature delivery and explicit specification, planning, strict TDD,
  execution, and production hardening.
- Desired plugin manifests, new-machine setup scripts, and cross-machine setup verification.
- Firebase and Firestore safety boundaries for emulators, privileged Admin SDK access, rules, indexes, and live data.
- CI, pinned linting and formatting, Dependabot, Gitleaks, and protected-branch verification.

### Changed

- Replaced implicit Superpowers workflows with selective personal workflows so lightweight UI iteration remains light.
- Made generated-image UI ideation opt-in and code-native browser or simulator exploration the default.
- Made `AGENTS.md` canonical while retaining Claude compatibility links and repository shims where useful.

### Security

- Added staged, pre-push, and full-history Gitleaks checks as complementary secret-scanning layers.
- Kept credentials, OAuth sessions, production data, and machine-specific trust state outside the Git-backed setup.

### Upgrade notes

Pull the repository, run `npm run bootstrap`, refresh the configured Codex and Claude plugins, and start new
tasks in both products.

[unreleased]: https://github.com/pdugan20/agent-tooling/compare/v0.10.0...HEAD
[0.10.0]: https://github.com/pdugan20/agent-tooling/compare/v0.9.0...v0.10.0
[0.9.0]: https://github.com/pdugan20/agent-tooling/compare/v0.8.0...v0.9.0
[0.8.0]: https://github.com/pdugan20/agent-tooling/compare/v0.7.0...v0.8.0
[0.7.0]: https://github.com/pdugan20/agent-tooling/compare/v0.6.0...v0.7.0
[0.6.0]: https://github.com/pdugan20/agent-tooling/compare/v0.5.0...v0.6.0
[0.5.0]: https://github.com/pdugan20/agent-tooling/compare/v0.4.2...v0.5.0
[0.4.2]: https://github.com/pdugan20/agent-tooling/compare/v0.4.1...v0.4.2
[0.4.1]: https://github.com/pdugan20/agent-tooling/compare/v0.4.0...v0.4.1
[0.4.0]: https://github.com/pdugan20/agent-tooling/compare/v0.3.0...v0.4.0
[0.3.0]: https://github.com/pdugan20/agent-tooling/compare/patrick-delivery-v0.2.0...v0.3.0
[0.2.0]: https://github.com/pdugan20/agent-tooling/releases/tag/patrick-delivery-v0.2.0
