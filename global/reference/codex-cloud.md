# Run an iOS task in Codex Cloud

Use this workflow for a private environment with an iOS app and `agent-tooling` as sibling
checkouts. Each new task gets its own files. Resume the same chat to keep work in progress.

## Start a task

Pick the app under Location in a new Cloud chat. The saved Start skill didn't always
reach the first turn in our tests. Start the request with this line, then describe the work.

> Follow agent-tooling/global/reference/codex-cloud.md first. Prepare this computer for iOS work.

1. From the workspace, read `agent-tooling/global/AGENTS.md`, the app's `AGENTS.md` and the relevant
   nested guides. Check both repositories with `git status --short --branch` and `git rev-parse HEAD`.
   Compare against the intended source branches when the task needs current code. Preserve local edits.
2. For a preview, check the runner early. On our Linux machines, `mountpoint -q /tmp/codex-swift`
   succeeded when the compiler was attached. Use the official counter build below to confirm.
   If the runner reports a missing path, [check the computer](#prepare-or-repair-the-environment)
   before spending time on dependencies for a preview-only request.
3. Inspect [the startup script](../../scripts/cloud-ios.sh) and the
   [shared bootstrap](../../scripts/bootstrap.sh) in the trusted checkout. From the **app root** run
   `bash ../agent-tooling/scripts/cloud-ios.sh`. Append `--node` for a task that needs Node 26.
   A fresh computer may ask for permission to write the home links and install the tools. Check the
   scope before granting one-time access. Leave conflicting files in place.
4. Check the printed versions in a new shell. If it doesn't include the tools, run
   `export PATH="$HOME/.local/bin:$PATH"` in each shell before the checks.
   The startup command uses Swift 6.4.4 and optionally Node 26.13.0 on Linux x86_64.
   It verifies downloads before unpacking them under `~/.local`.
   Run the app's portable checks. Use its lockfile for any extra packages.
5. Verify skills and previews separately, as described below. Report what ran, the observed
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

> Resume this computer. Run pwd first. List the live skills, open hig and swiftui-pro through
> the provider, then compare each selected skill with its linked SKILL.md. Report missing
> entries separately from mismatches. Leave the files unchanged.

## Check an iPhone preview

1. Use the built-in iPhone preview instructions and runner. Start with a tiny SwiftUI button
   that changes a count. Open the private preview and tap it. Record the before and after values.
2. Assemble the requested view in scratch using real app code and synthetic data. Keep the app
   checkout untouched for a smoke test. List any substitutions. Open the result, exercise a
   meaningful interaction and capture the visible result. Keep a recording only when requested.
3. Stop the listener after verification unless the user wants to try it. Check the port and both
   working trees. Keep the preview private and leave live services, sign-in and credentials out.

For a recording, add a request like this. Specify the controls and expected change.

> Record the rendered phone from the starting state through the taps and the result. Use
> synthetic data. Return a private MP4, verify the visible change in the recording and list
> any edits to the footage or substitutions in the view. If recording fails, return screenshots.

To [try the preview on a phone](https://help.openai.com/en/articles/20001545-using-codex-cloud),
ask to leave the listener running and open the private link with the same account.
Ask the agent to stop it when finished.

The preview renders a SwiftUI subset. Use a Mac for Xcode builds, signed Simulator tests,
device integrations and final visual checks.

## Prepare or repair the environment

Use one private configuration per app. In a working Default task attach the app and
`agent-tooling` on their intended branches, allow the access the tools need and use a
[private preview port](https://learn.chatgpt.com/docs/environments/cloud-environments#preview-an-app-or-connect-over-ssh).
Test the button, then [save the configuration for future tasks](https://learn.chatgpt.com/docs/environments/cloud-environments#reuse-settings-from-a-running-task).
For a clean start, leave the install script empty and run the startup command in the new task.
Check the app, tests and live skills in a new chat before switching names. Start another fresh
chat later to catch a different starting filesystem. Keep a copy of the working settings.

In December 2026, new chats from saved settings ran iPhone previews. Later chats on one
of the same configurations had an older tooling checkout and no compiler mount. Clearing the
install script afterward didn't change those files. [Publishing a prepared filesystem](https://learn.chatgpt.com/docs/environments/cloud-environments#reuse-and-update-saved-state)
also left the mount missing in our tests. These observations don't identify the platform cause.

- **Missing compiler path.** Run the tiny button through the official runner. If it fails with
  that path, keep the error and task link. Resume a working preview chat, or try a new Default
  task with the same source and authorized repository access. Leave the managed path alone.
  Installing Linux Swift or opening another port won't supply its files.
- **Missing guide or script.** Check the tooling remote and branch. We saw `origin/main` ahead of
  the task checkout. In a clean, trusted tooling checkout, review `git diff HEAD..origin/main`.
  If the target is verified and HEAD is strictly behind, `git merge --ff-only origin/main`
  updates just that checkout. Preserve local edits and diverged branches. Run the startup command
  from the app root. This restored our links. The preview compiler was still missing.
- **Button works but the app view fails.** Reduce the view and isolate unsupported imports,
  resources or modifiers in the scratch copy. Report which parts ran.
- **Preview builds but won't open.** Check the listener, the selected private port and browser
  permission. Use the task's preview link. Don't publish a public URL.
