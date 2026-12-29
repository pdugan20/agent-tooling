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
   on its default branch as sibling checkouts. Confirm both are allowed in this workspace.
   Use only the access and private ports the project needs.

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
Verify both checkouts with `git status --short --branch` and `git rev-parse HEAD`.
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
Keep their source checkouts attached. Leave credentials, Mac settings and plugins out.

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

## Decide what to publish

[Save and publish have different effects](https://learn.chatgpt.com/docs/environments/cloud-environments#reuse-and-update-saved-state).

- **Save** records settings. Reopen them to verify the description, repositories,
  branches, scripts, visibility and ports. Check runtime changes in a new task.
  Editing a command does not prove it ran.
- **Publish** or **Republish** captures the prepared filesystem for future tasks.
  Use it after changing installed tools, dependencies or links. First check the actual
  tool versions, project smoke test, both working trees, and unexpected files such as
  scratch instructions in `/workspace/AGENTS.md`. Resolve conflicts and check for
  sensitive files without printing their contents. Wait for publication to finish.
- **Existing chats** keep their files. Repository refresh can update linked content
  without rerunning setup. It cannot create a new link just because the list changed.

## Prove it in a fresh web chat

Select the named location in Codex on the web. Start a new chat and send this check.

> Run pwd first. Before opening files, report the skills offered by the live catalog
> and whether the Start skill and shared instructions were supplied. Read
> agent-tooling/global/AGENTS.md and the project AGENTS.md. Check both revisions and
> working trees. For every name in agent-tooling/config/cloud-skills.txt, verify the
> home skill link with test -ef against its source and open SKILL.md through the
> skill provider. Report links and provider reads separately. Change nothing.

Every selected skill should pass both checks. Also run the project’s readiness check.
Verify private previews in a new runtime. Record the environment, date, revisions,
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
