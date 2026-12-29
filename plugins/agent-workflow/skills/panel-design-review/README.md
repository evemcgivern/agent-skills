# Panel Design Review

[![MIT License](https://img.shields.io/badge/license-MIT-green.svg)](../../../../LICENSE) [![Version](https://img.shields.io/badge/version-0.4.0-informational.svg)](CHANGELOG.md)

[![Claude: Code full, app no](https://img.shields.io/badge/Claude-Code%20%E2%9C%94%20%C2%B7%20app%20%E2%9C%96-brightgreen)](../../../../README.md#compatibility) [![Codex / ChatGPT: Codex partial, ChatGPT no](https://img.shields.io/badge/Codex%20%2F%20ChatGPT-Codex%20%E2%97%90%20%C2%B7%20ChatGPT%20%E2%9C%96-yellow)](../../../../README.md#compatibility) [![Other agents: partial](https://img.shields.io/badge/Other%20agents-%E2%97%90-yellow)](../../../../README.md#compatibility)
> The Claude app and ChatGPT cannot run it. Codex can hold its reply until its subagents finish, so the main thread may block between steps. Other agents need subagents.

> Status: one real run of the full panel. The lean size, the default, has not been run as written. Log time and tokens in every run.

Reviews a design before you build it, while you stay in control. It checks the design's facts against the real system, has one agent draft it, has the strongest available model try to break it, asks you the open questions in batches, spot-checks the one claim the design rests on, and files issues only when you say so. Use with `/panel-design-review`, "review this design with a panel" or "run a design review with agents".

## Two sizes

| Size | Who works | When |
|---|---|---|
| **Lean (default)** | One designer (UX for screens, architect for data, API or security), one adversarial reviewer | Most designs |
| **Full panel** | A lead, specialist agents, a shared code map and a merge agent | Only when you ask |

> **The full panel uses a LOT of tokens.** Use it for difficult design decisions that need careful implementation. In one test it used about 4.1 million subagent tokens, against 0.75 million for one agent with one review, and two judges rated the designs about level.

Both sizes stop after two review rounds, unless you ask for more, and offer you a simpler design.

## What it is for

It is for deciding how to build something before you build it, when being wrong would be expensive.

One AI session that designs alone can guess how your system works and approve its own ideas. This skill works against both:

1. It checks your real database and code first, read-only.
2. One agent drafts the design. In a full panel, separate agents draft from their own specialties, such as the subject, user experience and accessibility.
3. A different agent tries to break it.
4. You make the product decisions, in batches.
5. The final design is written from your decisions. Issues are filed only if you say so.

You get a reviewed design, a diagram where parts connect, your recorded decisions and a list of what was not checked.

It is not for writing code, reviewing a pull request, fixing a bug or getting a quick opinion.

## Other possible uses

The skill was not built for these, and none has been tried.

| Use | Expected fit |
|---|---|
| Pressure-test a design you already wrote | Good. Point it at the file or issue. |
| Plan a risky migration or vendor switch | Good. The facts check matters most here. |
| Turn a large vague idea into filed issues | Good, if a real system exists to check. |
| Change a team process or policy | Weaker. The facts check needs documents or data to read. |
| Plan writing, marketing or research | Poor. A brainstorm or a panel of advisors fits better. |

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

The session asks what is missing once, writes the brief and a facts file, then runs the review. Add "use the full panel" for the large size. You answer one batch of questions at the start and one after the review. Nothing is filed until you authorise it.

**Skip it when**
- The change is small, easy to undo and needs no product decision.
- You want a quick opinion.

## How it works

See the [architecture diagram](docs/architecture.svg). It also comes as a [page you can download](docs/architecture.html).

For a short guide inside a session, run `/agent-workflow:panel-design-review help`.

## What it needs

- A host that can start subagents, such as Claude Code or Codex.
- Read-only access to the real system, for the facts check.
- `efficient-frontier-routing`, from this plugin, for model choice.

## What was and was not tested

A person ran this flow by hand once. Then one design ran as a full panel and again as one agent with one review:

| | Full panel | One agent, one review |
|---|---|---|
| Average judge score out of 100 | 80 | 85 |
| Subagent tokens | about 4.1 million | about 0.75 million |

The difference in score is inside the tie margin set beforehand. Each judge preferred the design it read first. Each size found something that the other missed. The lean size was added after this run and has not been run as written.

## Install

<!-- install:begin -->
Pick your platform. Steps expand below. The [Install section of the collection README](../../../../README.md#install) has the full guide.

<details>
<summary><b>Claude Code (terminal CLI)</b> — recommended</summary>

```bash
claude plugin marketplace add evemcgivern/agent-skills
claude plugin install agent-workflow@evemcgivern-skills
```

This installs the whole `agent-workflow` plugin, so you also get its other skills: `agent-doctor`, `ambition`, `check-worth`, `efficient-frontier-routing`, `fable-chief-agent`, `goal-checklist`, `handoff`, `loose-ends`, `mission`, `orchestrator`, `problem-first`, `quick-recap`, `relay`, `sonnet-prompt-improver`, `stay-within-limits`, `summary`, `up-to-speed`. Run it as `/agent-workflow:panel-design-review`. Inside a session, the same thing is `/plugin marketplace add evemcgivern/agent-skills`, then `/plugin install agent-workflow@evemcgivern-skills`.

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
- `references/`: panel table, problem statement, diagram rules and help.
- `docs/`: the architecture diagram.
- `VERSION` and `CHANGELOG.md`: package version history.
