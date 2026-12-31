# Chats and tickets

Read this only when its task comes up. If it disagrees with the working agreement in
`AGENTS.md`, the working agreement wins.

Use this when work covers several tickets, several chats or a stack of pull requests. It
decides who does what. It doesn't allow a chat to start other chats, push, merge or message
anyone. Those still need Patrick's approval.

## Who does what

- **Coordinator chat.** One per project. It groups tickets, sets the order, makes sure two
  chats don't edit the same files, and brings Patrick decisions. It doesn't write product code.
- **Work chat.** One per connected piece of work, which can cover several tickets. It writes
  the code, gets it reviewed by an agent that didn't see it being written, fixes the findings
  and shows Patrick the result. It owns its whole stack.
- **Landing chat.** It only merges what Patrick approved. It doesn't review code. If
  something blocks a merge, it sends the whole list to the work chat in one message.

Chats talk to each other directly. Never ask Patrick to pass something on. Run at most three
work chats at once unless he asks for more. A small job with one ticket needs none of this.

## What goes in one chat

| Case | What to do |
| --- | --- |
| Tickets build on each other | One chat, with stacked pull requests |
| One ticket needs several pull requests or repositories | One chat |
| The same change across many screens | One chat. Patrick approves the first batch before the rest |
| Small fixes in the same area | One chat, with separate pull requests |
| Unrelated tickets | Separate chats, which can run at the same time |
| A ticket is blocked by another | Wait for it, or stack on it in the same chat |
| Two chats need the same file | The coordinator gives it to one chat, and the other waits |
| A new problem turns up | It gets its own ticket. Fix it now only if it blocks the current work |
| A chat gets too long or loses track | Save the progress on the ticket. A new chat picks up from there |
| A merge problem comes up after the work chat ended | The coordinator hands the ticket to a new chat |
| Design work that needs Patrick's eye | He works in that chat directly |

## Show what is waiting on Patrick

Move a ticket to In Review only when it's ready for him, with a comment saying what to look
at. Everything in In Review is waiting on him. Use the closest state where a team has no In
Review.

Linear can move a ticket to In Review by itself as soon as its pull request is marked ready.
The automated reviews are only starting then, so move the ticket back to In Progress. Return
it to In Review once every review comment is answered.

## Sources

Checked December 31, 2026. Read them again before changing these rules.

- [OpenAI, Codex best practices](https://learn.chatgpt.com/guides/best-practices). Keep one
  chat per coherent unit of work, and don't use one chat for a whole project.
- [OpenAI, Symphony](https://openai.com/index/open-source-codex-orchestration-symphony/).
  Tickets, sessions and pull requests don't have to match one to one. Blocked work waits. Most
  people there could manage three to five sessions.
- [Linear, GitHub integration](https://linear.app/docs/github). Pull request activity can
  change a linked ticket's status.
- [Anthropic, agent teams](https://code.claude.com/docs/en/agent-teams). A single session
  works better for work done in order, edits to the same files or many dependencies.
- [Anthropic, Claude Code best practices](https://code.claude.com/docs/en/best-practices).
  Clear the context between unrelated tasks, and use a reviewer that hasn't seen the code
  being written.

The roles, the limit of three and the case table are Patrick's decisions, made with those
sources in mind.
