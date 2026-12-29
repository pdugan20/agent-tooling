# Run an iOS task in Codex Cloud

Use this workflow for a private environment with an iOS app and `agent-tooling` as sibling
checkouts. Each new task gets its own files. Resume the same chat to keep work in progress.

## Start a task

Pick the app's environment and start the request with this line.

> Follow agent-tooling/global/reference/codex-cloud.md first. Prepare this computer for iOS work.

1. From the workspace, read `agent-tooling/global/AGENTS.md`, the app's `AGENTS.md` and the relevant
   nested guides. Check both repositories with `git status --short --branch` and `git rev-parse HEAD`.
   Compare against the intended source branches when the task needs current code. Preserve local edits.
2. Inspect [the startup script](../../scripts/cloud-ios.sh) and the
   [shared bootstrap](../../scripts/bootstrap.sh) in the trusted checkout. From the **app root** run
   `bash ../agent-tooling/scripts/cloud-ios.sh`. Append `--node` for an app with a Node 26 resolver.
   A fresh computer may ask for permission to write the home links and install the tools. Check the
   scope before granting one-time access. Leave conflicting files in place.
3. Check the printed versions in a new shell. If it doesn't include the tools, run
   `export PATH="$HOME/.local/bin:$PATH"` in each shell before the checks.
   The command uses Swift 6.4.4 and optionally Node
   26.13.0 on Linux x86_64. It verifies downloads before unpacking them under `~/.local`.
   Run the app's portable checks. Use its lockfile for any extra packages.
4. Verify skills and previews separately, as described below. Report what ran, the observed
   result and anything that still needs a Mac.

## Verify the skills

The bootstrap links the guide and reference folder, the [shared skills](../../config/cloud-skills.txt),
`swiftui-pro`, `ios-accessibility` and selected app skills. Check each link with
`test ~/.agents/skills/hig -ef .agents/skills/hig` or the equivalent for its source.
Check the active skill list and open the required entries through the skill provider.
A readable file alone proves only that the file is present.

If the current chat still has its original list, use the permitted instructions directly
from the checkout for this turn. Keep owner approvals in force. In two tests, closing the chat
for about 11 minutes, reopening it and running `pwd` before the catalog check gave us all the
linked skills. An immediate reload didn't. The refresh trigger and timing can vary.
Check again on resume and report missing entries separately. Reinstalling matching links
doesn't force a refresh.

## Check an iPhone preview

1. Use the built-in iPhone preview instructions and runner. Start with a tiny SwiftUI button
   that changes a count. Open the private preview and tap it. Record the before and after values.
2. Assemble the requested view in scratch using real app code and synthetic data. Keep the app
   checkout untouched for a smoke test. List any substitutions. Open the result, exercise a
   meaningful interaction and capture the visible result. Keep a recording only when requested.
3. Stop the listener after verification unless the user wants to try it. Check the port and both
   working trees. Keep the preview private and leave live services, sign-in and credentials out.

The preview renders a SwiftUI subset. Use a Mac for Xcode builds, signed Simulator tests,
device integrations and final visual checks.

## Prepare or repair the environment

Use one private configuration per app. In a working Default task attach the app and
`agent-tooling` on their intended branches, allow the access the tools need and use a
[private preview port](https://learn.chatgpt.com/docs/environments/cloud-environments#preview-an-app-or-connect-over-ssh).
Test the button, then [save the configuration for future tasks](https://learn.chatgpt.com/docs/environments/cloud-environments#reuse-settings-from-a-running-task).
Start a **new** task from the saved name and repeat the checks above before replacing any working setup.

In our December 2026 tests, saving settings kept the iPhone compiler available. The new
task still needed the startup command. [Publishing the prepared filesystem](https://learn.chatgpt.com/docs/environments/cloud-environments#reuse-and-update-saved-state)
preserved installed tools, but the runner failed with a missing `/tmp/codex-swift` in fresh tasks.
Treat this as a troubleshooting clue. Retest after platform changes.

- **Missing compiler path.** Run the tiny button through the official runner. If it fails with
  that path, keep the error and task link. Try a new Default task with the same source. Leave
  the managed path alone. Installing Linux Swift or opening another port won't supply its files.
- **Missing script.** Check the tooling checkout and branch. A background refresh can lag.
  Preserve changes and use a clean checkout at a verified revision.
- **Button works but the app view fails.** Reduce the view and isolate unsupported imports,
  resources or modifiers in the scratch copy. Report which parts ran.
- **Preview builds but won't open.** Check the listener, the selected private port and browser
  permission. Use the task's preview link. Don't publish a public URL.
