# Panel Design Review

[![MIT License](https://img.shields.io/badge/license-MIT-green.svg)](../../../../LICENSE) [![Version](https://img.shields.io/badge/version-0.1.0-informational.svg)](CHANGELOG.md)

[![Claude: Code full, app no](https://img.shields.io/badge/Claude-Code%20%E2%9C%94%20%C2%B7%20app%20%E2%9C%96-brightgreen)](../../../../README.md#compatibility) [![Codex / ChatGPT: Codex partial, ChatGPT no](https://img.shields.io/badge/Codex%20%2F%20ChatGPT-Codex%20%E2%97%90%20%C2%B7%20ChatGPT%20%E2%9C%96-yellow)](../../../../README.md#compatibility) [![Other agents: partial](https://img.shields.io/badge/Other%20agents-%E2%97%90-yellow)](../../../../README.md#compatibility)
> The Claude app and ChatGPT cannot run it. Codex can hold its reply until its subagents finish, so the main thread may block between steps. Other agents need subagents.

> Status: proposed flow, not yet tested in a real run. The first run should log time and tokens.

Runs a design through a panel of subagents while you stay in control. It writes a one-page brief, checks the design's facts against the real system before any design agent runs, relays the brief to design agents, has the strongest available model try to break the first drafts, hands each team its share of the findings, asks you every open question in one batch, merges from your answers only, spot-checks the one claim the design rests on, and files issues only when you say so. Use with `/panel-design-review`, "review this design with a panel" or "run a design review with agents".

## When and how to use it

**Use it when**
- A design touches a real system, such as a database or a code base, and a wrong fact would be costly.
- You want several specialist views and one adversarial review before you commit.
- You want every product decision to stay with you.

**Try it**

```text
/panel-design-review
Review this design with a panel: <one line goal>
```

The session asks what is missing once, writes the brief and a facts file, then runs the panel. You answer one batched set of questions. Nothing is filed until you authorise it.

**Skip it when**
- The design is small enough for one agent and one review.
- You want a quick opinion.

## What it needs

- A host that can start subagents, such as Claude Code or Codex.
- Read-only access to the real system, for the facts check.
- `efficient-frontier-routing`, from this plugin, for model choice.

## What was and was not tested

A person ran this flow by hand once. The skill itself has not been run. Three things went wrong in that manual run, and the skill is written to catch them: a wrong note about what the code saved, a wrong count of affected rows (1, not 9), and a diagram nobody could check by eye. The first real run should log time and tokens.

## Install

<!-- install:begin -->
Pick your platform. Steps expand below. The [Install section of the collection README](../../../../README.md#install) has the full guide.

<details>
<summary><b>Claude Code (terminal CLI)</b> — recommended</summary>

```bash
claude plugin marketplace add evemcgivern/agent-skills
claude plugin install agent-workflow@evemcgivern-skills
```

This installs the whole `agent-workflow` plugin, so you also get its other skills: `agent-doctor`, `ambition`, `check-worth`, `efficient-frontier-routing`, `fable-chief-agent`, `goal-checklist`, `handoff`, `mission`, `orchestrator`, `problem-first`, `quick-recap`, `sonnet-prompt-improver`, `stay-within-limits`, `up-to-speed`. Run it as `/agent-workflow:panel-design-review`. Inside a session, the same thing is `/plugin marketplace add evemcgivern/agent-skills`, then `/plugin install agent-workflow@evemcgivern-skills`.

Update later with `claude plugin marketplace update evemcgivern-skills`, then `claude plugin update agent-workflow@evemcgivern-skills`.

To install only this skill, copy it from a clone of the repo:

```bash
git clone https://github.com/evemcgivern/agent-skills.git && cd agent-skills
scripts/install.sh panel-design-review   # into ~/.claude/skills/panel-design-review
```

Add `--project <repo-path>` for one repository only, or `--force` to replace a copy you already have.

</details>

<details>
<summary><b>Claude Code desktop app</b></summary>

In a local Code session choose **+ → Plugins → Add plugin**, enter `evemcgivern/agent-skills` as the marketplace, then install **agent-workflow** (it brings the plugin's other skills too).

Local desktop and CLI sessions share user-scope installs. Cloud Code sessions do not load local plugins; commit this skill folder to your repository's `.claude/skills/panel-design-review/` instead.

</details>

<details>
<summary><b>Codex (CLI, IDE extension, desktop app)</b> — works with a limit</summary>

```bash
git clone https://github.com/evemcgivern/agent-skills.git && cd agent-skills
scripts/install.sh --target codex panel-design-review   # into ~/.agents/skills/panel-design-review
```

Add `--project <repo-path>` to install into that repository's `.agents/skills/panel-design-review/` instead. Or copy this folder by hand to `~/.agents/skills/panel-design-review/`, or `.agents/skills/panel-design-review/` in a repository; keep every file in it together. Start a new session and invoke the skill by name. See the [Codex skills docs](https://developers.openai.com/codex/skills-and-plugins).

**Limit:** Codex runs subagents in parallel but can hold its reply until they finish, so the main thread may block between steps.

</details>

<details>
<summary><b>Other agents: Gemini CLI, Antigravity CLI, Cursor, GitHub Copilot, Windsurf, OpenCode, Cline</b> — works with a limit</summary>

These agents load `SKILL.md` folders directly. Copy this whole folder to the place your agent reads:

- Gemini CLI, Antigravity CLI, Cursor, GitHub Copilot, OpenCode: `~/.agents/skills/panel-design-review/` for personal use (`scripts/install.sh --target codex panel-design-review` does this), or `<repo>/.agents/skills/panel-design-review/` for one repository.
- Windsurf: `<repo>/.agents/skills/panel-design-review/`.
- Cline: `<repo>/.cline/skills/panel-design-review/`, `<repo>/.claude/skills/panel-design-review/` or `~/.cline/skills/panel-design-review/`.

**Limit:** Works where the agent can start subagents and read the system; without subagents the steps run one at a time in the main session.

</details>

<details>
<summary><b>Claude app: not supported</b></summary>

The Claude app has no subagents.

Use Claude Code or Codex on your computer instead.

</details>

<details>
<summary><b>ChatGPT: not supported</b></summary>

ChatGPT has no documented subagents.

Use Claude Code or Codex on your computer instead.

</details>

<!-- install:end -->

## Contents

- `SKILL.md`: skill instructions and metadata.
- `VERSION` and `CHANGELOG.md`: package version history.
