# Relay: one message to every linked session

You type `/relay --all <message>` in one session. Every session it is linked to
gets your words. Each one follows them within its own permissions, and asks its
own user before any push, merge, deploy, delete or spend.

[Open the diagram](relay-all.html). Made with the diagram-design skill. Open it in a browser.

## Steps

1. The sender reads its linked peers from its state file. With none, it tells you and sends nothing. (`plugins/agent-workflow/skills/relay/SKILL.md:39`)
2. It sends your words unchanged to each peer, in one command. One peer that cannot be reached does not stop the others. (`plugins/agent-workflow/skills/relay/scripts/relay.py:167`, `send_all`)
3. It tells you who got the message and who did not. (`SKILL.md:39`)
4. Each peer gets an `ALL` message that says it is unverified. A peer does not reply. (`SKILL.md:176`)
5. If the message asks for a push, merge, deploy, delete or spend, the peer asks its own user first. Otherwise it follows the message within its own permissions. (`SKILL.md:176`)

## Not checked

- Delivery to a live Claude session and to an open Codex window. Only the script's unit tests ran.
- That the `[--all]` hint shows in the Claude and Codex command lines.
- The diagram was not looked at in a rendered image. The packaged checks passed.
