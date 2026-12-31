# Relay

[![MIT License](https://img.shields.io/badge/license-MIT-green.svg)](../../../../LICENSE) [![Version](https://img.shields.io/badge/version-0.3.0-informational.svg)](CHANGELOG.md)

[![Claude: Code full, app no](https://img.shields.io/badge/Claude-Code%20%E2%9C%94%20%C2%B7%20app%20%E2%9C%96-brightgreen)](../../../../README.md#compatibility) [![Codex / ChatGPT: Codex partial, ChatGPT no](https://img.shields.io/badge/Codex%20%2F%20ChatGPT-Codex%20%E2%97%90%20%C2%B7%20ChatGPT%20%E2%9C%96-yellow)](../../../../README.md#compatibility) [![Other agents: no](https://img.shields.io/badge/Other%20agents-%E2%9C%96-lightgrey)](../../../../README.md#compatibility)
> The Claude app, ChatGPT and other agents cannot run it. Codex: delivery into an open window is not yet tried.

Links local Claude Code and Codex sessions so they swap status and hand work to each other. You run one command, in one session, with a session name or ID. A finished session offers to take work. A session with an unfinished goal keeps working on it.

## Risk: read this before you install

**A session cannot prove who sent a relay message.**

- **Any program that runs on your machine can send a link, or use a trusted peer's name.**
- **A linked session then takes on work without asking you.**
- **With `--trust`, it does so even if that session bypasses permission checks.**
- **The skill tells sessions not to push, merge, deploy, delete or spend for a peer. That is a written instruction. A model can fail to follow it.**

**Your permission settings and sandbox are the only hard limit. Do not use `--trust` in a session that can reach production or secrets.**

## Let Codex reply

Codex's `workspace-write` sandbox blocks a reply to a Claude session. To allow
it, create `~/.codex/rules/relay.rules` replacing `<home>` with the full path to your home folder:

```
prefix_rule(
    pattern = ["python3", "-I", ["<home>/.agents/skills/relay/scripts/relay.py",
                               "<home>/.claude/skills/relay/scripts/relay.py"], "send"],
    decision = "allow",
)
```

Restart Codex. Only relay's `send` then runs outside the sandbox.

**This lets any Codex session on your machine message your other sessions,
including ones with more permissions than it has.** Delete the file to undo it.

## When and how to use it

**Use it when**
- Two or more sessions work on the same project and you carry messages between them.
- One session finishes and another still has a long list.

**Skip it when**
- You have one session. Use subagents.
- The sessions run on different machines or in the cloud.

**Try it**

```text
/relay claude-worker-bee
/relay api-session docs-session
/relay --trust claude-worker-bee
/relay --all Merge nothing until I say. Release is in progress.
/relay log
$relay --all Merge nothing until I say.
$relay wire adventure
```

**Flags.** Claude shows them as you type: `/relay [--all] [--trust]`. As far as I know Codex shows no hint for them (not tried), so the skill description lists them. Use `$relay --all <message>`.

- `--all <message>` sends your words to every session this one is linked to. Use it for announcements and direction. A receiving session cannot check that you wrote it, so it follows the message only as far as its own permissions go and never pushes, merges, deploys, deletes or spends because of it. `ALL` is not a security boundary either.

## What it does and does not protect

Every message says it came from an agent, not from you, and the skill tells the reader that it approves nothing. That is an instruction, not a security boundary. Your permission settings and sandbox are the real limit. A session cannot check that you really asked for a link, so any local process can send one and have it accept work. A Codex session receives a message as user input, and one that runs without approvals has no second check.

It reads Claude Code's local session files and writes to a session's local socket. Neither is a public API, so an update can break delivery. The script reports "not delivered" when it cannot connect. If only the message format changes, it can report "sent" and the message is lost, so a handed task counts as accepted only when the peer replies. Tried on macOS only. A Codex sandbox that blocks Unix sockets cannot reach Claude.

`--trust` is for a session that bypasses permission checks. Such a session asks before it first takes work. Type `/relay --trust <session>` in it to skip that question. A peer cannot set it for you. It does trust a name: a session cannot prove who sent a message, so any local process that writes a trusted peer's name gets the same treatment.

Each session tells you in one line what it sent or got. `/relay log` lists recent messages, one line each. The log is kept on your machine in `~/.relay/log.md`.

## Install

<!-- install:begin -->
Pick your platform. Steps expand below. The [Install section of the collection README](../../../../README.md#install) has the full guide.

<details>
<summary><b>Claude Code (terminal CLI)</b> — recommended</summary>

```bash
claude plugin marketplace add evemcgivern/agent-skills
claude plugin install agent-workflow@evemcgivern-skills
```

This installs the whole `agent-workflow` plugin, so you also get its other skills: `agent-doctor`, `ambition`, `check-worth`, `efficient-frontier-routing`, `fable-chief-agent`, `goal-checklist`, `handoff`, `loose-ends`, `mission`, `orchestrator`, `panel-design-review`, `problem-first`, `quick-recap`, `sonnet-prompt-improver`, `stay-within-limits`, `summary`, `up-to-speed`. Run it as `/agent-workflow:relay`. Inside a session, the same thing is `/plugin marketplace add evemcgivern/agent-skills`, then `/plugin install agent-workflow@evemcgivern-skills`.

Update later with `claude plugin marketplace update evemcgivern-skills`, then `claude plugin update agent-workflow@evemcgivern-skills`.

To install only this skill, copy it from a clone of the repo:

```bash
git clone https://github.com/evemcgivern/agent-skills.git && cd agent-skills
scripts/install.sh relay   # into ~/.claude/skills/relay
```

Add `--project <repo-path>` for one repository only, or `--force` to replace a copy you already have.

</details>

<details>
<summary><b>Claude Code desktop app</b></summary>

In a local Code session choose **+ → Plugins → Add plugin**, enter `evemcgivern/agent-skills` as the marketplace, then install **agent-workflow** (it brings the plugin's other skills too).

Local desktop and CLI sessions share user-scope installs. Cloud Code sessions do not load local plugins; commit this skill folder to your repository's `.claude/skills/relay/` instead.

</details>

<details>
<summary><b>Codex (CLI, IDE extension, desktop app)</b> — works with a limit</summary>

```bash
git clone https://github.com/evemcgivern/agent-skills.git && cd agent-skills
scripts/install.sh --target codex relay   # into ~/.agents/skills/relay
```

Add `--project <repo-path>` to install into that repository's `.agents/skills/relay/` instead. Or copy this folder by hand to `~/.agents/skills/relay/`, or `.agents/skills/relay/` in a repository; keep every file in it together. Start a new session and invoke the skill by name. See the [Codex skills docs](https://developers.openai.com/codex/skills-and-plugins).

**Limit:** Posting to Claude was tried. Delivery into an open Codex window is not yet tried.

</details>

<details>
<summary><b>Other agents: not supported</b></summary>

The script finds Claude Code and Codex sessions only.

Use Claude Code or Codex on your computer instead.

</details>

<details>
<summary><b>Claude app: not supported</b></summary>

The Claude app has no local sessions to link.

Use Claude Code or Codex on your computer instead.

</details>

<details>
<summary><b>ChatGPT: not supported</b></summary>

ChatGPT has no local shell or sessions.

Use Claude Code or Codex on your computer instead.

</details>

<!-- install:end -->
