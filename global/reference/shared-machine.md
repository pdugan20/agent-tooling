# Working on the shared Mac

Read this only when its task comes up. If it disagrees with the working agreement in
`AGENTS.md`, the working agreement wins.

## Temporary checkout lifecycle

- Keep permanent repositories in `Documents/Github`. Do not create sibling task-specific clones or worktrees there; reuse the current checkout for ordinary exploration.
- When an isolated checkout is justified and allowed, prefer an existing suitable checkout or an app-managed worktree outside `Github`. This does not make worktrees or strict workflows mandatory. Record its purpose, owner chat, branch, shared-object dependencies, and retirement condition.
- At batch closeout, report which temporary checkouts are still needed and which can be archived or removed. Preserve unfinished work, recoverable Git history, needed ignored configuration, and useful evidence before cleanup; check running processes and dependent checkouts first.
- Use the app's archive action for app-managed worktrees and Git worktree removal for manually managed worktrees. Preserve needed ignored files separately. Local deletion, branch deletion, pushes, and PR changes retain their existing authorization boundaries; do not treat a closed PR or archived chat as permission to discard local work.

## Heavy jobs on a shared machine

- On a shared machine, check its concurrency limits before starting
  implementation. The tooling index in `~/.codex/local/account-notes.md`
  points to them when there are any. Use one existing chat to collect
  decisions and order queue writes across related work. This grants no new
  authority to delegate or publish.
- Run full type checks, typed lint, full test suites and large builds through the heavy-job command that `~/.codex/local/account-notes.md` names for the machine, when there is one. It starts the job right away when there's room and otherwise waits for a running job to finish, so let it wait and don't start the job another way. A check of a few files doesn't need it. In Codex a hook joins the line for you when the job starts in a plain shell command. Add the heavy-job command yourself inside quotes or a script, such as a job started with tmux.
- When the session-start context says the machine is short on memory, stop the dev servers and Simulators you no longer need before starting new work, and reuse a dev server already running from your checkout when it fits the task.
- Check the machine's memory again before you start each dev server, backend, browser test run, checkout, clone or full fetch, not only when the session starts. The account notes name the command. The same alert also reaches a running chat after its shell commands.
- While memory is short, start nothing new. Stop the servers you started that aren't in active use, ask Patrick about any he may still be using, and tell him the machine is slowing his work.
- Count your own servers before adding one. Keep one preview per task you're actively showing Patrick, and stop the previews from work he has finished reviewing.
- Don't make a second checkout or clone of a large repository to rebase or inspect a branch. Rebase in the checkout you already have, or leave a stale base to the landing check.

This rule exists because a chat ran three web servers, two backends, browser test runs and a second full checkout of a large repository for 30 minutes after a memory alert it never saw, while background Git maintenance in the same repository ran away, and the machine stopped responding.

## Wait for the actual work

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
