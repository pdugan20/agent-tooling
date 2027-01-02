# Previews

Read this only when its task comes up. If it disagrees with the working agreement in
`AGENTS.md`, the working agreement wins.

## Local preview controls

- Patrick views previews from another device through Tailscale. Never give only localhost, and never give a raw LAN IP address. DHCP changes the address, and local certificates and sign-in allowlists don't cover it. Give the private Tailscale Serve URL with port and route for every preview, and verify it with normal certificate validation, including any sign-in flow, before sharing it. Then confirm the page hydrated by checking that something that runs only in the browser responds, such as the theme following the system setting or a menu opening. When the dev server blocks its scripts for the Tailscale origin, the page still shows its server HTML, so it looks right while nothing on it works. The machine-specific preview command and setup are in `~/.codex/local/account-notes.md`.
- Never write a machine's name or Tailscale address into a repository, script or settings file. Renaming the machine
  changes its address. On January 1, 2027 that had broken 17 preview links and a project's local sign-in. Ask Tailscale
  each time with `tailscale status --self --json | jq -r '.Self.DNSName | rtrimstr(".")'`. For Vite, pass the name when
  you start it, as `__VITE_ADDITIONAL_SERVER_ALLOWED_HOSTS`. When a setting has to hold the name, have the command that
  starts the app update it. The one exception is the name Cloud uses to reach the Mini, `HOST` in `scripts/mini_ssh.py`.
  Sources, checked January 1, 2027. [Tailscale, machine names](https://tailscale.com/docs/concepts/machine-names) says a
  rename changes the address, and [Vite](https://vite.dev/config/server-options) documents the variable.
- Check UI and runtime changes on a local dev server, shared through a private Tailscale Serve route when Patrick looks from another device. Don't open, wait on, or sign in to a pull request's cloud preview environment unless he asks for it: those take many minutes to deploy, and their sign-in often fails while they start. When repository guidance asks for cloud-preview validation, give the local evidence and say in the pull request that the cloud preview wasn't checked.
- Keep TanStack Query Devtools and its floating launcher disabled in Patrick's local previews across sessions. For projects using Vite, preserve `VITE_SHOW_IN_APP_QUERY_DEV_TOOLS=false` when starting or restarting Vite, including in new worktrees, detached sessions, and sanitized environments. Do not enable it unless Patrick explicitly asks.
- Start a preview through the preview command that `~/.codex/local/account-notes.md` names for its project, when there is one, and stop it with that command once the work it supports is done or handed off. Before you finish, stop any other dev server you started unless Patrick is still using it. A scheduled cleanup stops dev servers that have run from a temporary checkout for more than a day. When Patrick wants one kept longer, mark it with the keep command the account notes give for that cleanup.
