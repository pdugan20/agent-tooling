# Run an iOS task in Codex Cloud

Use this workflow for a private environment with an iOS app and `agent-tooling` as sibling
checkouts. Each new task gets its own files. Resume the same chat to keep work in progress.

## Start a task

Pick the app under Location in a new Cloud chat. The saved Start skill didn't always
reach the first turn in our tests. Start the request with this line, then describe the work.

> Run `git -C /workspace/agent-tooling pull --ff-only origin main && bash /workspace/agent-tooling/scripts/cloud-update.sh`.
> Then follow agent-tooling/global/reference/codex-cloud.md and prepare this computer for iOS work.

The first line matters. A published environment opens with older code, as explained in
[start from current code](cloud-environments.md#start-from-current-code).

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
   Run the app's checks as described in [Run the tests](#run-the-tests).
5. Verify skills and previews separately, as described below. Report what ran, the observed
   result and anything that still needs a Mac.

## Run the tests

A Cloud chat can't write to most of the home folder. Run this in each shell first, or Swift and Wrangler
stop with a read-only or missing folder error.

```bash
export XDG_CACHE_HOME=/tmp/cache XDG_CONFIG_HOME=/tmp/config npm_config_cache=/tmp/npm-cache
```

| App | What runs in Cloud | What needs a Mac |
| --- | --- | --- |
| NextUp | `swift test --package-path Packages/NextUpCore` | The app, its unit tests and UI tests |
| Audiobook | In `backend/resolver`, `npm ci`, `npm run typecheck`, `npm test` and `npx wrangler deploy --dry-run` | All Swift tests |

Audiobook's shared Swift code imports Apple frameworks such as `os` and `CryptoKit`, so it can't compile
on Linux. Open a pull request and its CI runs those tests on the Mini. SwiftPM may warn that it can't write
to `~/.swiftpm`. The tests still run.

## Verify the skills

Skills come from the project's list, as in
[the environment guide](cloud-environments.md#skills-come-from-one-list). Run
`python3 /workspace/agent-tooling/scripts/cloud_skills.py` to set them up and name any that are missing.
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
2. Find the screen's entry point and its existing sample data in the app. Try the original
   sources first. If the build fails, save the first diagnostic. Keep any adaptations in scratch
   and list the views you reused, changed or left out. Keep accounts, credentials and live data out.
3. Check the requested state on screen. For a populated detail page, verify the title, artwork
   and at least one item. Tap a control and check the content actually changes. A counter only
   checks the runner. A working Retry button only checks the loading overlay.
4. Check both working trees. Stop test listeners. If the user wants to try the screen, follow
   the handoff below. Otherwise stop the app listener too and check the port is free.

### Take control of a live preview

Add this to the task after naming the screen and the interaction to test.

> Open the populated screen in the built-in iPhone preview. Verify the interaction, then
> return to the loaded starting state. Leave the correct tab in front on the Cloud Desktop
> and keep the private preview running. Give me the private preview link,
> the first thing to try and the steps to restart this exact preview.

- On your computer, reopen the same task. Open **Desktop** in the side panel if available.
  Select [Take over](https://learn.chatgpt.com/docs/browser#use-the-cloud-browser-or-computer)
  to interact. Select **Return control** when Codex should continue.
- On your phone, sign in with the account that owns the environment. Open the
  [private link from the task](https://help.openai.com/en/articles/20001545-using-codex-cloud#preview-an-iphone-or-ipad-app).
  If the link is missing, check the actual listening port under
  [HTTP Previews](https://learn.chatgpt.com/docs/environments/cloud-environments#preview-an-app-or-connect-over-ssh).
  On your phone, `localhost` points to the phone itself.

If the server stopped, resume the same chat and ask Codex to restart the saved source
on the same port. A new chat has separate files. Ask Codex to stop the listener when done.

### Save a recording

Name the controls and expected change. If someone is using the live preview, capture in
a separate task. Keep the source and sample data private. To replay a scratch build, attach
the same Swift files, local assets and a checksum list. Verify them before building.

> Use Cloud Desktop's continuous tab recorder if available. Capture just the preview tab
> with sample data. Start before scrolling and keep the original frame timestamps. Return a
> private MP4. Check the text is readable, the scroll has intermediate positions and the tap
> changes the expected content. Report the capture method, edits and any substitutions in
> the view. If only screenshots are available, return labelled stills.

Check motion in the decoded frames. In one test, a 15 fps file assembled from screenshots
showed just three scroll positions. A Chromium tab recording of the same view showed 87.
Static sections can lower the average frame rate of a variable frame rate recording.

The [browser preview](https://help.openai.com/en/articles/20001545-using-codex-cloud#preview-an-iphone-or-ipad-app)
supports a subset of SwiftUI. In a small Swift Preview 0.1.4 test,
`Image(systemName: "checkmark.circle.fill")` drew an outline. Check unexpected icons or text
styles in a standalone SwiftUI view. For typography, symbols, materials, motion, signed tests
and device integrations, use a Mac with Xcode and the
[iOS Simulator workflow](https://learn.chatgpt.com/use-cases/ios-simulator-bug-debugging).

## Prepare or repair the environment

Keep both iOS environments published. A new chat then starts with Swift, the tools and the skills
in place, and can run the tests above without a permission prompt. It can't run the iPhone preview.
For a preview, start a Default chat with the same repositories and run the startup command there.

To make or replace an environment, use one private configuration per app. In a working Default task
attach the app, `agent-tooling` and the private workflows repository on their intended branches, allow the access the tools need and
use a [private preview
port](https://learn.chatgpt.com/docs/environments/cloud-environments#preview-an-app-or-connect-over-ssh).
Test the button, then [save the configuration for future
tasks](https://learn.chatgpt.com/docs/environments/cloud-environments#reuse-settings-from-a-running-task).
For a clean start, leave the install script empty. In the new task run the startup command, then
`python3 /workspace/agent-tooling/scripts/cloud_skills.py`, which sets up every other skill. Check
the app, tests and live skills in a new chat before switching names. Start another fresh chat later
to catch a different starting filesystem. Keep a copy of the working settings.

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
- **Button works but the app view fails.** In a December 2026 test the runner rejected a
  source folder with more than 512 Swift files. Passing just the screen file then failed with
  `no such module 'SwiftData'`. Check file count and imports separately. Try the app's existing
  SwiftUI components with local sample data. Label that result as a partial preview and keep
  the full app's build status separate. Recheck the limits when the runner changes.
- **Preview builds but won't open.** Check the listener, the selected private port and browser
  permission. Use the task's preview link. Don't publish a public URL.
