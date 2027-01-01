# Long work and other sessions

Read this only when its task comes up. If it disagrees with the working agreement in
`AGENTS.md`, the working agreement wins.

Use this for work that takes more than about 10 minutes, or when you're waiting on another
chat, a cloud session or a subagent.

## Estimates

Before the work starts, give a range based on a timed run of the same kind of work. If there
isn't one, say there's nothing to base an estimate on. When it runs past the range, say so
right away with the reason and a new range. Keep time spent waiting on a person or CI out of
the work estimate, and name what you're waiting for.

## Updates

Report when a step finishes, something is blocked or the plan changes. Say what's done, what
was checked and what's left. Patrick should never have to ask.

While he's in the chat, don't wait silently for more than about a minute. Split a longer wait, and
say what's still running. A chat that waited three to five minutes looked stopped to him, twice on
January 1, 2027. That limit is his preference, so it has no outside source.

## Watch the other session

- Check its first step within 2 minutes. Most wrong commands and missing access show up there.
- After that, check its status at least every 5 minutes. Use a finish event where the host
  supports one. Never sleep through a long fixed timer.
- When it goes quiet, find out whether it's still working before you restart it. A long build
  is quiet too.

## Keep the instructions somewhere it can read again

Keep one progress comment on the ticket with the current instructions, decisions, what's done
and the next step. Edit that comment instead of adding new ones. When Patrick changes
something, update it before carrying on. Reread it before each new step and after the chat's
history is shortened.

Without a ticket, use a local file. Keep private details in a local file too, because a team
can read its tracker.

## Turn slowdowns into tickets

Write down each slowdown, workaround or possible improvement when it happens, in the project's
retro notes or the ticket's progress comment. Include how long it took and the cause, if known.

At the end of each ticket:

1. Search the project for a ticket that already covers it. Add the evidence there if one exists.
2. File a new ticket in the same project's backlog for each one worth fixing. Link it to the
   current ticket, and mark what blocks it or what it blocks.
3. Tell Patrick what was filed and which waits can't be avoided, with the reason.

Fix it straight away only when it blocks the current ticket. Leave one-off delays in the notes.
This doesn't approve work on the new tickets.

## Edge cases

| Case | What to do |
| --- | --- |
| Patrick is away | Leave him the question and keep going on anything already approved |
| Several chats are running | They report to the coordinator, which brings him one thing at a time |
| The same correction fails twice | Save the progress and start a new chat from it |

## Sources

Checked December 31, 2026. Read them again before changing these rules.

- [OpenAI, following goals](https://learn.chatgpt.com/use-cases/follow-goals). A useful update
  names the checkpoint, what was verified, what remains and whether the work is blocked.
- [OpenAI, Symphony spec](https://github.com/openai/symphony/blob/main/SPEC.md). A session
  with no activity for 5 minutes counts as stalled by default.
- [OpenAI, Symphony workflow](https://github.com/openai/symphony/blob/main/elixir/WORKFLOW.md).
  One persistent comment on the ticket is the source of truth for progress. Improvements outside
  the current ticket get their own backlog ticket in the same project, linked to the current one.
  Checked again January 1, 2027.
- [Google SRE, postmortems](https://sre.google/sre-book/postmortem-culture/), checked January 1,
  2027. A written record includes the follow-up actions that stop a problem coming back.
- [Anthropic, memory](https://code.claude.com/docs/en/memory). Instructions given only in
  conversation can be lost when the history is compacted.
- [Anthropic, Claude Code best practices](https://code.claude.com/docs/en/best-practices).
  Watch the first minute, and start over after two failed corrections.

The estimate rule, the 2-minute check, filing slowdowns at the end of each ticket and the edge
cases are Patrick's decisions. Anthropic guidance on filing slowdowns wasn't found.
