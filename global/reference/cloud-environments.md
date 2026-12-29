# Create or maintain a Codex Cloud environment

Use this checklist when creating, editing, repairing or reviewing a saved environment.
For a task on an existing iOS computer, start with the [iOS runbook](codex-cloud.md).

## Check what is already there

1. Open [Codex Cloud settings](https://chatgpt.com/settings/codex-cloud). Match the saved
   environment, repository owners, branches and visibility. The picker’s `+1` means one
   more repository. If a name is missing, check the GitHub connection in **Manage**
   before replacing anything.
2. For an existing environment, record its current scripts, ports, access and last working
   checks privately. Keep credentials and personal data out of the record. Check for
   unfinished work in the setup chat before publishing anything from it.
3. For a new environment, choose **Create environment**. Keep it private unless sharing
   was requested. Attach the project and [agent-tooling](https://github.com/pdugan20/agent-tooling)
   on its default branch as sibling checkouts. Confirm each is allowed in this workspace.
   Use only the access and private ports the project needs.

## Inventory project skills before setup

Keep a private checklist for each environment. Start with the project's current default
branch, its AGENTS.md, local skill directories and plugin selections. Check any team
skill repository and personal workflow dependencies. Record each source, branch, path,
expected skill names and exclusions. Resolve duplicate names to one canonical source.
The everyday list covers only the shared baseline.

Attach every source the installer needs. Check each owner under **Manage** using the
right GitHub connection. In the computer, check each origin's identity and compare
HEAD with the live branch using `git ls-remote`. A connector file read, a cached
checkout and Git access are separate checks. Test picker visibility independently.

## Set up the computer

- **Description** tells someone when to pick this project. Include the first command or
  prompt if the task needs one. Keep the distinction between similar projects visible.
- **Install script** prepares repeatable dependencies and tools. Use the project’s pins
  and lockfiles. Preserve working steps and caches. Skip services and live credentials.
- **Start skill** explains which guides to read, how to start the project, which port to
  use and how to prove it is ready. For a CLI, check its version or a focused test.
  Do not assume the first turn received this text or any instructions from disk.

For iOS, use the [preview and recovery procedure](codex-cloud.md#prepare-or-repair-the-environment)
before changing a working setup. The startup command links the everyday and iOS skills.
Test the managed preview compiler separately from Linux Swift.

For other projects, save the configuration and open **Continue setup** or **Edit**.
Verify every checkout with `git status --short --branch` and `git rev-parse HEAD`.
Compare against the intended remote branches. An existing computer can lack a newly
selected repository. Resolve that checkout first. Preserve edits and divergent history.

Inspect the [bootstrap](../../scripts/bootstrap.sh) in the trusted checkout. Include this
line in the installer and run it in the setup computer as the ordinary task user.

```bash
bash /workspace/agent-tooling/scripts/bootstrap.sh --cloud --add-only
```

This links the shared guide, the reference folder and the skills selected by
[config/cloud-skills.txt](../../config/cloud-skills.txt). It preserves other links and
stops on conflicts. Pass extra project skill directories as arguments when needed.
Keep their source checkouts attached. Pass each selected folder containing SKILL.md
after `--add-only` in the saved installer and on the setup computer. A parent plugin
folder won't work. Verify every group is present, excluded names stay absent and a
second run preserves the same sources. Keep credentials out of scripts and snapshots.

## SSH to the Mini

Cloud bootstrap also links [mini-ssh](../../scripts/mini_ssh.py) in `~/.local/bin`.
It never connects during setup. On Linux it needs Python 3.11+, OpenSSH, Tailscale
MagicDNS for `mac-mini`, and private TCP proxy access to port 22.

For each trusted personal environment, check **Environment variables → Manage**.
Select **Personal**, choose the existing `MINI_SSH_BUNDLE_B64` vault entry and save.
Use **Apply to this chat** for the running machine and **Update environment** for
future chats using that configuration. Verify the binding in a fresh chat. Vault scope
alone does not confirm a running chat received it. Every process with this variable
can use the account's SSH key. Keep it out of shared or untrusted workloads.

Run `mini-ssh 'hostname && whoami'` to check the account. If the checkout has refreshed
but setup has not run, use `/workspace/agent-tooling/scripts/mini_ssh.py` directly.
Pass a single quoted remote shell command, or omit it for an interactive session.
Do not interpolate untrusted text into a command.

The vault value is Base64 of the login name, a newline, the Ed25519 host public key
line, a newline and the OpenSSH private key. Never print it or bake it into a setup
snapshot. The helper uses memory files and checks the host key before signing in.
On a mismatch, stop and verify the fingerprint on the Mini before updating the vault.

### Read or message a Mini chat

For a requested lookup, use `list_threads` and pass the returned remote-control
`hostId` and thread ID to `read_thread`. Confirm the host and target before sending.
When Cloud lacks a send tool, an approved message can go through the Mini's CLI.
Use the full path because SSH may start with a different PATH.

Check availability without sending anything.

```bash
mini-ssh '/Applications/ChatGPT.app/Contents/Resources/codex-cli/CodexCLI.app/Contents/MacOS/codex queue --help'
```

For a send, replace `--help` with `--thread THREAD_ID --message "TEXT"`. Use the exact
approved destination and shell-quote the message safely on both hosts. A queued
message can arrive after the current turn finishes. Check the destination before
retrying. This procedure was tested on the Mini only.

## What a new Cloud chat knows

Tested December 29, 2026 in a new web chat. It started with skill names and no descriptions, and
without the text of the project's AGENTS.md, the shared AGENTS.md or the Start skill.
Setting `omit_skill_descriptions = false` in `~/.codex/config.toml` made no difference, even though
the file was in the published computer. Codex on the Mac does follow that setting.

Until that changes, start a Cloud request with these lines, or name the skill you want.

> Run `git -C /workspace/agent-tooling pull --ff-only origin main && bash /workspace/agent-tooling/scripts/cloud-update.sh`.
> Then read /workspace/agent-tooling/global/AGENTS.md and the project's AGENTS.md.

The shared file lists which skill to load for which task.

### Start from current code

A published environment opens with the code it had when it was last published or refreshed. Codex
[refreshes repositories in the background](https://learn.chatgpt.com/docs/environments/cloud-environments#reuse-and-update-saved-state)
but doesn't say when. On December 29, new chats were still missing commits merged three hours earlier.

[cloud-update.sh](../../scripts/cloud-update.sh) moves every clean checkout in `/workspace` forward to its
default branch. It leaves alone any checkout with edits or its own commits. Publish again only when installed
tools, dependencies or links change.

## Decide what to publish

[Save and publish have different effects](https://learn.chatgpt.com/docs/environments/cloud-environments#reuse-and-update-saved-state).

- **Save** records settings. Reopen them to verify the description, repositories,
  branches, scripts, visibility and ports. Check runtime changes in a new task.
  Editing a command does not prove it ran.
- **Publish** or **Republish** captures the prepared filesystem for future tasks.
  Use it after changing installed tools, dependencies or links. First check the actual
  tool versions, project smoke test, every working tree, and unexpected files such as
  scratch instructions in `/workspace/AGENTS.md`. Resolve conflicts and check for
  sensitive files without printing their contents. Wait for publication to finish.
- **Existing chats** keep their files. Repository refresh can update linked content
  without rerunning setup. It cannot create a new link just because the list changed.

## Prove it in a fresh web chat

Finish any setup review. Reopen the saved settings to catch draft conflicts or blank
fields. Select the named location in Codex on the web. Start a new chat and include
the expected sources, names, exclusions and project checks in this request.

> Run pwd first. Before opening files, report the skills offered by the live catalog
> and whether the Start skill and shared instructions were supplied. Read
> agent-tooling/global/AGENTS.md and the project AGENTS.md. Check all revisions,
> remote access and working trees. For every everyday, team and project skill in the
> supplied inventory, verify its home link with test -ef against the expected source.
> Open each SKILL.md through the skill provider without executing the workflow.
> Report missing, extra and wrongly sourced names, exclusions, link counts and provider
> read counts per group. Do not install or repair anything before reporting.

Every selected skill should pass both checks. Also run the project’s readiness check.
Verify private previews in a new runtime. For approved Mini access, check SSH and
queue help before any manual setup. Report app readiness, private package access,
skills and SSH separately. Record the environment, date, revisions,
checks, limitations and a private task link. Keep account-specific evidence out of Git.

If links pass but discovery lags, close the task and resume it later. Run `pwd` and
repeat the provider check. Report first-turn and resumed results separately. If a link
is missing, check the checkout and setup user before reinstalling. If an environment
has lost a working capability, use the saved recovery steps before replacing it.

## Keep the setup current

Change the list in one place, `config/cloud-skills.txt`. When names change, compare
each prepared environment against the new list. Review extra links before removing any.
The additive command preserves retired links. A full `--cloud` run can remove links to
unlisted tooling skills, so include any required extra folders and check the result.
Repeat publication and fresh-chat checks for changed computers. For edits to an existing
skill, verify the refreshed revision and provider content before rebuilding.

Update this guide with changes to setup, verification or publication. Keep project commands
in project guides and change the iOS runbook when preview behavior changes.
