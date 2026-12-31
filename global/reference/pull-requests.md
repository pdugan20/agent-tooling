# Pull requests

Read this only when its task comes up. If it disagrees with the working agreement in
`AGENTS.md`, the working agreement wins.

## Production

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

## Hardening

Use only when explicitly requested. Audit edge cases, accessibility, performance, security, observability, test coverage, and release readiness in proportion to the feature's risk.

## Verification and review

For the team repository, also read `~/.codex/local/team-landing.md`.

Before telling Patrick how a platform or service behaves, or drafting a request for someone to change one of its settings, confirm the behavior from the live setting, its documentation or a harmless test, and say what you couldn't confirm. Read a screenshot or settings page in full before saying which setting blocks something. This rule exists because an agent advised removing a review rule on the belief that code owner files enforced the same review, then had Patrick ask an admin for a bypass that the merge queue ignores. A single queue attempt would have shown it.

An error in the area you are changing is your bug until shown otherwise; find its cause instead of working around it by bumping versions or retrying.

A pending check is not a pass: report merge and CI results per job with their final state, and say "still running" for anything not finished.

A regression test counts only once you have seen it fail without the fix and pass with it.

Patrick's standing direction: agents never need his permission to add or update unit tests, in any repository. Write the ones that protect the behavior you change, and don't ask first or list them as a decision for him. A repository rule that allows new unit tests only when the user asks for them is satisfied by this direction. Follow the test patterns in the nearest files, and leave out tests that only restate the code.

A subagent's report of success is a claim: read its diff and rerun its checks before repeating the result.

A ready pull request is not an approved one: before recommending a merge or a merge order, check each pull request's review decision against the branch's required approvals. The author's own review comments don't count. Until a pull request has the approvals it needs, its next step is getting reviewed.

Model review on a pull request, such as Codex, is capped. After two rounds on one kind of finding, change the approach instead of patching again, and after three rounds that found something, stop requesting reviews. Readiness doesn't need a clean result. Fix the accepted P0–P2 findings, then settle each one that's left yourself. Fix it, defer it to a tracked issue, or dismiss it with a reason, then reply on its thread and resolve it, and tell Patrick afterward what you decided. Bring a P0 finding to him before acting on it. A fail-open finding, where a check passes after a failure, always gets fixed. The rule lives here because skill rules can drop out of a session's context when it's compacted.

Split a feature behind a flag into at most two pull requests: one for shared library components, then one for the product code that uses them. Fold review fixes into each one once, right before it lands, and restack once. A longer stack makes every fix rebuild every branch above it.

Local model review before a change is posted gets one budget for the whole change, however many pull requests it's split into: one pass per pull request, with the total time stated before it starts. The passes can run at the same time; that is one review helper run more than once, which needs no orchestration workflow. Settle what it finds as above. A minor finding never starts another round or a rebuild of a stack, and more passes run only when Patrick asks for them. This rule exists because a six-pull-request stack ran about ten review passes one after another, each followed by a fix and a rebase of every branch, and took hours after its design was already approved.

Answer every review comment on the pull request itself, by a fix or a reply, then resolve the thread. An answer given only in chat leaves the thread open for everyone else.

When you watch pull requests for approvals, report every new review and comment too, and read each one before reporting the pull request as approved.

## Before asking Patrick to approve

Finish the reviews first. Mark the pull request ready, wait for the automated reviews on its
latest version and answer every comment. Then ask him, with the screenshot or result that
shows it works and a list of what's still unchecked. This applies where he reviews the change.
Repositories he owns still merge without his review.

| Case | What to do |
| --- | --- |
| He wants an early look at a design | Send screenshots right away. Call it an early look, not a request to approve |
| He wants to see it before the team does | Keep it a draft, and say the automated reviews haven't run |
| A fix changes how something works after he approved | Ask again, and say what changed |
| A fix keeps the behavior the same | His approval stands. Tell him afterward |
| An automated review never arrives | Ask for it once where the repository allows it, then tell him it's missing |
| A teammate approves first | It still waits for him |

The limits on repeated reviews above still apply.

## Before pushing fixes to an open pull request

Several review bots can comment on one pull request, and they finish minutes apart. Wait until
every one that started on the current version has finished, giving each 15 minutes from when it
started. Then fix the real bugs in one push and answer the rest with a reply. Read the open
comments again right before each push and merge.

This rule exists because an agent pushed after each bot's comments, three pull requests in a
row. Each push drew more comments and started more reviews.

## When a change removes something

List every way in, every option it offered and everyone who used it. Test each one in the
running app. Say which ones you didn't test. Don't say nobody is affected until all of them
are tested. Reading where a button appears isn't enough, because the screen behind it can
offer choices that exist nowhere else.

This rule exists because an agent said removing a menu item affected nobody. The old screen
behind it had two options the new one didn't, and an automated review caught it after Patrick
had approved the change.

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

## Linked Linear work

Use `plan-linear-work` and the local Linear rules for the linked issue and
project. A review or status request stays read-only.

- Before opening the PR, read the issue's acceptance criteria. Use `Part of`
  with the issue key when more changes, a rollout or verification will follow.
  Reserve `Fixes` for a merge that delivers the whole issue. A key in the branch
  name or title already links the issue, and Linear closes it on merge unless the
  description says `Part of`. Keep closing words such as "fixes" away from the
  key everywhere else, including commit messages.
- After each merge, release and milestone, read the tracker again. Compare
  the actual result with the issue and project separately. If work remains,
  name the missing evidence and next check. Keep later milestones queued.
  When Linear closed an issue that still has work left, reopen it and comment
  with what's left. Patrick has approved that in advance.
- Apply only authorized changes and read them back. At handoff, link the
  records, say what changed and surface any decision still needed. If the
  tracker is unavailable, report the unverified state and the proposed change.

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

## Sources

Checked December 31, 2026, for the sections on asking Patrick to approve, pushing fixes,
removing something and linked Linear work. Read them again before changing those sections.

- [OpenAI, GitHub code reviews](https://learn.chatgpt.com/use-cases/github-code-reviews). Use
  automated review to catch problems before a person reviews.
- [Anthropic, Claude Code best practices](https://code.claude.com/docs/en/best-practices). Ask
  for evidence, and have someone who didn't write the code review it. A reviewer asked to find
  problems always finds something, so act on what affects correctness.
- [CodeRabbit, use your budget efficiently](https://docs.coderabbit.ai/management/guides/use-coderabbit-budget-efficiently).
  Pushing each fix separately starts a review each time. Ask for one after the last fix.
- [Google, what to look for in a code review](https://google.github.io/eng-practices/review/reviewer/looking-for.html).
  Think through edge cases and think like a user.

- [Linear, GitHub integration](https://linear.app/docs/github). Closing words, words that don't
  close, and how branch names and titles link an issue.

The table and the steps for removing something are Patrick's decisions.
