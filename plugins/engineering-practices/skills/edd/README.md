# EDD: experiment-driven development

[![MIT License](https://img.shields.io/badge/license-MIT-green.svg)](../../../../LICENSE) [![Version](https://img.shields.io/badge/version-0.1.0-informational.svg)](CHANGELOG.md)

[![Claude: Code full, app no](https://img.shields.io/badge/Claude-Code%20%E2%9C%94%20%C2%B7%20app%20%E2%9C%96-brightgreen)](../../../../README.md#compatibility) [![Codex / ChatGPT: Codex full, ChatGPT no](https://img.shields.io/badge/Codex%20%2F%20ChatGPT-Codex%20%E2%9C%94%20%C2%B7%20ChatGPT%20%E2%9C%96-brightgreen)](../../../../README.md#compatibility) [![Other agents: full](https://img.shields.io/badge/Other%20agents-%E2%9C%94-brightgreen)](../../../../README.md#compatibility)
> The Claude app and ChatGPT cannot run it: they cannot run your commands or read your repo.

Tunes a prompt, setting, scoring rule or model choice against a number. It runs your experiment command, analyzes the result, finds the cause, fixes, verifies, and records a baseline. Guardrail metrics and sample sizes are fixed before the run. With `--auto` it runs an unattended loop that changes one file, keeps the change only if the number improves, and never pushes or merges.

## When and how to use it

**Use it when**
- You have a command that prints a number and want to move that number without breaking others.
- You want an unattended keep-or-discard loop on one file, with a spend cap you set.
- You doubt a scorer and want it checked before you trust a gain (`--audit`).

**Try it**
```text
/edd
/edd --auto
/edd --audit
```
You get a table of score against baseline with mean, SD and N, a guardrail block, and ranked causes. The loop leaves its branch unmerged for you to review.

**Skip it when**
- The number needs live audience traffic, such as emails, ads or landing pages. Only a real A/B test scores those.
- You have no command that prints a number.

## What it needs

- A git project and a command that prints one number.
- Node, for `scripts/blind-pairs.mjs` (plain Node, no install). The script pairs outputs for a blind review.
- For `--auto`: one file the loop may edit, guardrail commands with floors, a tuning set, a held-out set and a spend cap you approve.

## What was tried

One unattended run on a prompt in a private project, spending under 1 dollar of a 5 dollar cap. The loop mode has not been run end to end on other projects. Treat your first `--auto` run as a test of the skill, and keep the spend cap low.

## Install

<!-- install:begin -->
Pick your platform. Steps expand below. The [Install section of the collection README](../../../../README.md#install) has the full guide.

<details>
<summary><b>Claude Code (terminal CLI)</b> — recommended</summary>

```bash
claude plugin marketplace add evemcgivern/agent-skills
claude plugin install engineering-practices@evemcgivern-skills
```

This installs the whole `engineering-practices` plugin, so you also get its other skills: `audit-background-processes`, `background-jobs`, `launch-chrome-debug`, `llm-engineer`, `review-older-issues`, `root-cause-analysis`, `saas-metrics`, `service-debugging`, `spec-workflow`, `spec-workflow-drift`, `transactional-email`. Run it as `/engineering-practices:edd`. Inside a session, the same thing is `/plugin marketplace add evemcgivern/agent-skills`, then `/plugin install engineering-practices@evemcgivern-skills`.

Update later with `claude plugin marketplace update evemcgivern-skills`, then `claude plugin update engineering-practices@evemcgivern-skills`.

To install only this skill, copy it from a clone of the repo:

```bash
git clone https://github.com/evemcgivern/agent-skills.git && cd agent-skills
scripts/install.sh edd   # into ~/.claude/skills/edd
```

Add `--project <repo-path>` for one repository only, or `--force` to replace a copy you already have.

</details>

<details>
<summary><b>Claude Code desktop app</b></summary>

In a local Code session choose **+ → Plugins → Add plugin**, enter `evemcgivern/agent-skills` as the marketplace, then install **engineering-practices** (it brings the plugin's other skills too).

Local desktop and CLI sessions share user-scope installs. Cloud Code sessions do not load local plugins; commit this skill folder to your repository's `.claude/skills/edd/` instead.

</details>

<details>
<summary><b>Codex (CLI, IDE extension, desktop app)</b></summary>

```bash
git clone https://github.com/evemcgivern/agent-skills.git && cd agent-skills
scripts/install.sh --target codex edd   # into ~/.agents/skills/edd
```

Add `--project <repo-path>` to install into that repository's `.agents/skills/edd/` instead. Or copy this folder by hand to `~/.agents/skills/edd/`, or `.agents/skills/edd/` in a repository; keep every file in it together. Start a new session and invoke the skill by name. See the [Codex skills docs](https://developers.openai.com/codex/skills-and-plugins).

</details>

<details>
<summary><b>Other agents: Gemini CLI, Antigravity CLI, Cursor, GitHub Copilot, Windsurf, OpenCode, Cline</b></summary>

These agents load `SKILL.md` folders directly. Copy this whole folder to the place your agent reads:

- Gemini CLI, Antigravity CLI, Cursor, GitHub Copilot, OpenCode: `~/.agents/skills/edd/` for personal use (`scripts/install.sh --target codex edd` does this), or `<repo>/.agents/skills/edd/` for one repository.
- Windsurf: `<repo>/.agents/skills/edd/`.
- Cline: `<repo>/.cline/skills/edd/`, `<repo>/.claude/skills/edd/` or `~/.cline/skills/edd/`.

</details>

<details>
<summary><b>Claude app: not supported</b></summary>

The Claude app cannot run your commands or read your repo.

Use Claude Code or Codex on your computer instead.

</details>

<details>
<summary><b>ChatGPT: not supported</b></summary>

ChatGPT cannot run your commands or read your repo.

Use Claude Code or Codex on your computer instead.

</details>

<!-- install:end -->
