# Adding to CI

Read this only when its task comes up. If it disagrees with the working agreement in
`AGENTS.md`, the working agreement wins.

## CI time you add

When a change adds a CI step or job, changes when one runs, or adds tests to a suite that gates merges, measure its cost before calling the work done. Record its wall time when it runs, whether it becomes the last job before the required check, and how often it will run on pull requests and the default branch. Check the skip condition on a change that should not trigger it, because a skip that never fires charges every pipeline. Put those numbers in the pull request.

A gating suite that grows with each feature needs a time limit that fails the change pushing it over, so the cost lands on the pull request that adds it. Read `~/.codex/local/ci-timing.md` when it exists for repository-specific measurement commands.
