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

### Make the project's Node the default

The Cloud image comes with its own Node, 24.22.3 on December 31, 2026. Installing the project's version isn't
enough, and neither is an `export PATH` line in the Start skill. Each command a chat runs starts a new shell, and
on that date five environments with other pins were still running the image's Node. Put this in the install script
after the line that installs the pinned Node, with the folder that holds it.

```bash
bash /workspace/agent-tooling/scripts/cloud-tools-path.sh /workspace/.app-tools/node_modules/.bin
```

[cloud-tools-path.sh](../../scripts/cloud-tools-path.sh) adds the folder to the startup files Bash reads, then opens
a new shell to check that it comes first. When a computer has several projects, pass the main one's folder. Republish
after the project's pin changes, because a new chat keeps the version that was published.

To check it, run `node --version` as the first command in a new chat and compare it with the project's pin.

Sources, checked December 31, 2026. Read them again before changing this section.

- [Codex, cloud environments](https://learn.chatgpt.com/docs/environments/cloud-environments#manual-setup). The
  install script prepares tools, and republishing saves the prepared files for new chats. It doesn't say how to
  change the default Node.
- [Claude Code, cloud environments](https://code.claude.com/docs/en/cloud-environments). Claude's machines also have
  a default Node. To use the other one, it says to put its folder first on `PATH` in the same command as `node`.
- [Bash startup files](https://www.gnu.org/software/bash/manual/html_node/Bash-Startup-Files.html). Which files a
  login shell and an interactive shell read.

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

## An environment is missing from the new-chat list

First check that it's published. OpenAI says an environment
[isn't available until then](https://learn.chatgpt.com/docs/environments/cloud-environments#an-environment-or-its-updates-arent-available-for-a-task).
The `list_cloud_environments` app tool gives each environment's ID and says whether it's ready and runnable.

If it's ready and still missing, this is a known OpenAI bug. The environment is fine, so don't rebuild, republish or
replace it. On December 31, 2026 the bug hid every environment that uses a repository from the second connected GitHub
account, in the Mac app and the browser. Settings still listed them, with that repository as "Unknown repository", and
they still ran.

Patrick starts cloud chats from the Mac app or the command line. Don't start them from the browser for him, and don't
use the browser list to decide whether an environment works. To start one that's missing:

1. On a Mac, read `~/.codex/local/cloud-chats.md` when it exists. It names the launcher that opens one in the Mac app
   and sends the shared rules.
2. From the command line, run `codex exec --cloud --env ENV_ID` with the lines from
   [What a new Cloud chat knows](#what-a-new-cloud-chat-knows) at the top of the prompt.

These are the reports. A daily ChatGPT task called **Watch Codex Cloud bugs** reads the first four and messages Patrick
when something changes, so don't add another watcher or file the same bug again.

- [#56426](https://github.com/openai/codex/issues/56426), several GitHub accounts. The closest match, with Patrick's
  comment on it
- [#66809](https://github.com/openai/codex/issues/66809), environments missing from the list
- [#55757](https://github.com/openai/codex/issues/55757), a published environment missing from the list
- [#71963](https://github.com/openai/codex/issues/71963), Patrick's request to start cloud chats with Full access
- [#50182](https://github.com/openai/codex/issues/50182), the command line doesn't list environments

Checked December 31, 2026, when all five were open. Look at them again before repeating any of this. If the Mac app's
list shows every environment again, tell Patrick and ask before removing the launcher or changing the watcher. The
watcher also follows the Full access request, which is separate.

## What a new Cloud chat knows

A Cloud chat starts in `/workspace`, above every checkout. Codex [looks for AGENTS.md](https://learn.chatgpt.com/docs/agent-configuration/agents-md)
from the repository root down to the starting folder, so it misses the one in each project. The link at
`~/.codex/AGENTS.md` isn't loaded either. All nine environments started without both on December 31, 2026.

Global instructions for Cloud come from the Codex box under **Custom instructions** in
[ChatGPT's Personalization settings](https://chatgpt.com/settings/personalization). It holds these lines. Keep this
copy and the setting the same. They point to the files, so a rule changes in one place.

> Before starting work:
>
> 1. If `/workspace/agent-tooling` exists, run `git -C /workspace/agent-tooling pull --ff-only origin main && bash /workspace/agent-tooling/scripts/cloud-update.sh`, then read `/workspace/agent-tooling/global/AGENTS.md`.
> 2. Before working in a repository, read its `AGENTS.md` and any others in the folders you change.
> 3. If a step fails, say so and continue.

| How the chat starts | What happens |
| --- | --- |
| On the web | It gets the setting. Two of two new chats updated their checkouts and read the files without being asked |
| In the desktop app | The setting says it applies. Not tested |
| `codex --cloud`, `codex exec --cloud` or the launcher | It doesn't get the setting. Put the lines in the first message |

An instruction can still be missed. Anthropic says agents follow one
[nearly every time](https://code.claude.com/docs/en/best-practices), without a guarantee. Keep a rule that can't have
exceptions in a check, such as CI or a branch rule.

A command can hit a read-only disk. On December 31 that happened with and without `--effort persistent`. A chat can
ask for write access and try again. `--sandbox` and `developer_instructions` are refused with `--cloud`.

### Skills

OpenAI says Cloud chats get [skills stored in the repository](https://learn.chatgpt.com/docs/environments/cloud-environments#current-limitations),
and that personal skills on a Mac don't sync. Setup links ours into `~/.agents/skills`. On December 31, 2026, chats
started in the browser listed and used them. Chats started from the command line in all nine environments listed
none, in the first message or the second, although every link worked.

So `cloud-update.sh` ends by running [cloud_skills.py](../../scripts/cloud_skills.py). It prints what's ready and what
each skill is for, and marks the ones that wait to be named or approved. It names anything that should open and
doesn't, and any project skill setup left out. The working agreement tells each chat to use that list and to say the
count in its first reply. A missing skill needs the installer run again and the environment republished.

To check that a chat picks skills without being told, give a new one an ordinary task that fits a skill, don't name the
skill, and read its commands for that `SKILL.md`.

### Check this again

After changing the setting, start a new chat and ask something only an AGENTS.md answers, without naming the file.
Then read its commands. A right answer isn't enough, because a chat can find the file by searching. The proof is that
it ran the update first.

Sources, checked December 31, 2026. Read them again before changing this section.

- [Codex, AGENTS.md](https://learn.chatgpt.com/docs/agent-configuration/agents-md) and
  [Personalize ChatGPT](https://learn.chatgpt.com/docs/personalize). Where instructions come from.
- OpenAI's Codex Cloud plugin 0.2.25, `skills/runtime/references/cloud-tasks.md`. Names the setting for Cloud.
  No public page found.
- [Claude Code, cloud environments](https://code.claude.com/docs/en/cloud-environments). Claude's cloud sessions don't
  get personal instructions either.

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

## Prove it in a fresh chat

Finish any setup review. Reopen the saved settings to catch draft conflicts or blank
fields. Start a new chat in the environment from the Mac app or the command line. An agent can only
use the command line, where the chat doesn't get the custom instructions or a list of skills. That
proves tools, links and files. Ask Patrick to start one in the Mac app to prove that rules and skills load
without being named. Include the expected sources, names, exclusions and project checks in this request.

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
