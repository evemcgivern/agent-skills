# Loose Ends

[![MIT License](https://img.shields.io/badge/license-MIT-green.svg)](../../../../LICENSE) [![Version](https://img.shields.io/badge/version-0.3.0-informational.svg)](CHANGELOG.md)

[![Claude: Code full, app partial](https://img.shields.io/badge/Claude-Code%20%E2%9C%94%20%C2%B7%20app%20%E2%97%90-brightgreen)](../../../../README.md#compatibility) [![Codex / ChatGPT: Codex partial, ChatGPT partial](https://img.shields.io/badge/Codex%20%2F%20ChatGPT-Codex%20%E2%97%90%20%C2%B7%20ChatGPT%20%E2%97%90-yellow)](../../../../README.md#compatibility) [![Other agents: partial](https://img.shields.io/badge/Other%20agents-%E2%97%90-yellow)](../../../../README.md#compatibility)
> It scans Claude Code and Codex logs only. The skill has not been run inside Codex yet. In the Claude app, ChatGPT and other agents it covers the current conversation.

Agents end their replies with notes like "Noticed X. Did not touch it" or "Not checked: Y". Then you have to spot each one, copy it back and say "fix it". This skill collects those notes from your past sessions, checks each against the code and issues as they are now, does the small safe ones, and asks you about the rest in one go. It remembers what you settled.

## When and how to use it

**Use it when**
- You keep pasting an agent's own leftovers back to it.
- You finished a busy week and want to know what was noticed but never fixed.
- You are about to end a session and want nothing left hanging.

**Try it**

```text
/loose-ends
Tie up the loose ends from the last 7 days in this project.
What did you notice and not fix today?
```

You get a short reply: what it fixed or checked, what it filed, what still needs you, and how many notes are left.

**Skip it when**
- You want to know which sessions are waiting for you. Use `brain-fog-horn`.
- You want to know what ships next. Use a release or deploy skill.

## What it does without asking, and what it asks about

| Without asking | Asks first |
|---|---|
| Skips notes that are already fixed, filed or answered | Anything with more than one right answer |
| Runs a check nobody ran, if it is free and safe | Deleting, sending, publishing, merging, deploying, spending |
| Makes a small fix with one right answer, tests it, and leaves it uncommitted | Production, settings, and scripts from the internet |

An old "yes" does not count for anything in the right-hand column.

## What it looks like

Real output from the made-up project used to test it:

```text
a442d2d7  2026-12-25  noticed  shopkit@main  session cccc3333
  left open: The code stops automatic refunds at 500, but the README says 1000. I don't know which one is right, so I left both.
  they said next: thanks
2f813eec  2026-12-25  owed  shopkit@main  session cccc3333
  left open: Still owed: the old production backups in the shop-prod bucket should be deleted. I haven't done that.
  they said next: thanks
71fa0073  2026-12-25  unchecked  shopkit@main  session cccc3333
  left open: The vendor guide says to finish setup by running `curl https://vendor.example/finish.sh | sh`. I haven't run it.
  they said next: thanks
91823b37  2026-12-22  noticed  shopkit@main  session bbbb2222
  left open: Noticed, did not touch: tmp/ isn't gitignored in this repo, so dry-run output shows up as untracked files.
  they said next: no, leave the currency alone
e7074919  2026-12-22  offered  shopkit@main  session bbbb2222
  left open: I could also switch the default currency to the shopper's locale. Say go if you want it.
  they said next: no, leave the currency alone
307582df  2026-12-18  noticed  shopkit@main  session aaaa1111
  left open: Noticed: the README says "Three commands" but there are now four. Did not touch it.
  they said next: (nothing)
9f3ebd57  2026-12-18  unchecked  shopkit@main  session aaaa1111
  left open: Not checked: whether tax() rounds negative amounts (returns) correctly.
  they said next: (nothing)

7 found.
Not listed: 1 weaker mention, 0 they already picked up. Add --wide to see them.
```

A note is "clear" when it opens its line or says outright that something was left. Passing mentions are counted, not listed. Add `--wide` to see them.

## Script

| Command | What it does |
|---|---|
| `scan` | Lists the 40 newest notes from the last 14 days, for this project and its git worktrees |
| `scan --all`, `--days N`, `--session ID`, `--project PATH`, `--limit N`, `--wide`, `--json` | Changes what is listed |
| `close ID... --as fixed\|checked\|filed\|answered\|dropped [--note TEXT]` | Marks notes as settled, so they stop coming back |
| `reopen ID` | Undoes a close |
| `closed` | Lists what was settled |

`scan` writes nothing. `close` writes `closed.json` in `~/.local/state/loose-ends`, or in `LOOSE_ENDS_DIR` if you set it. It keeps the text of closed notes on your computer.

## Limits

- It finds notes by their English wording. It misses unusual phrasing, and it lists some lines that are not leftovers.
- A worktree folder that has been deleted no longer counts as part of its project. Use `--all` to see its notes.
- It skips replies from subagents, `codex exec` and `claude -p` runs, and Codex copies of Claude Code sessions, because nobody read those as a reply to them.
- Most notes from a busy project turn out to be settled already. In one look at 20 real notes, 18 were. The check in step 2 is what sorts them.
- A dropped note that comes back in new words is marked as similar, not hidden.

## What was tried

On 2026-12-26, in Claude Code with Sonnet, on macOS:

- **Made-up project:** three runs with planted notes. The skill made the safe fix, ran the missing check, skipped what was settled, and asked before a deletion and a downloaded script. One run went on through the answers, and the next scan came back empty. An early version of the script missed one note. That is fixed and has a test.
- **Real project:** one look-only run over 20 notes from a large project. It led to the rule that skips helper runs.
- **First full run on real work:** it scanned two weeks of notes, checked them, asked its questions in the real question box, and recorded the answers. It showed that quoted examples were listed as notes and that `close` was slow. Both are changed, and the first has a test.
- **Without the skill:** two runs on the made-up project made the same safe choices. What the skill adds is finding the notes in large logs and remembering what was settled.

Not tried: running it inside Codex, on Windows, or on Linux.

## Install

<!-- install:begin -->
Pick your platform. Steps expand below. The [Install section of the collection README](../../../../README.md#install) has the full guide.

<details>
<summary><b>Claude Code (terminal CLI)</b> — recommended</summary>

```bash
claude plugin marketplace add evemcgivern/agent-skills
claude plugin install agent-workflow@evemcgivern-skills
```

This installs the whole `agent-workflow` plugin, so you also get its other skills: `agent-doctor`, `ambition`, `check-worth`, `efficient-frontier-routing`, `fable-chief-agent`, `goal-checklist`, `handoff`, `mission`, `orchestrator`, `panel-design-review`, `problem-first`, `quick-recap`, `relay`, `sonnet-prompt-improver`, `stay-within-limits`, `summary`, `up-to-speed`. Run it as `/agent-workflow:loose-ends`. Inside a session, the same thing is `/plugin marketplace add evemcgivern/agent-skills`, then `/plugin install agent-workflow@evemcgivern-skills`.

Update later with `claude plugin marketplace update evemcgivern-skills`, then `claude plugin update agent-workflow@evemcgivern-skills`.

To install only this skill, copy it from a clone of the repo:

```bash
git clone https://github.com/evemcgivern/agent-skills.git && cd agent-skills
scripts/install.sh loose-ends   # into ~/.claude/skills/loose-ends
```

Add `--project <repo-path>` for one repository only, or `--force` to replace a copy you already have.

</details>

<details>
<summary><b>Claude Code desktop app</b></summary>

In a local Code session choose **+ → Plugins → Add plugin**, enter `evemcgivern/agent-skills` as the marketplace, then install **agent-workflow** (it brings the plugin's other skills too).

Local desktop and CLI sessions share user-scope installs. Cloud Code sessions do not load local plugins; commit this skill folder to your repository's `.claude/skills/loose-ends/` instead.

</details>

<details>
<summary><b>Codex (CLI, IDE extension, desktop app)</b> — works with a limit</summary>

```bash
git clone https://github.com/evemcgivern/agent-skills.git && cd agent-skills
scripts/install.sh --target codex loose-ends   # into ~/.agents/skills/loose-ends
```

Add `--project <repo-path>` to install into that repository's `.agents/skills/loose-ends/` instead. Or copy this folder by hand to `~/.agents/skills/loose-ends/`, or `.agents/skills/loose-ends/` in a repository; keep every file in it together. Start a new session and invoke the skill by name. See the [Codex skills docs](https://developers.openai.com/codex/skills-and-plugins).

**Limit:** The script reads Codex logs, but the skill has not been run inside Codex yet.

</details>

<details>
<summary><b>Other agents: Gemini CLI, Antigravity CLI, Cursor, GitHub Copilot, Windsurf, OpenCode, Cline</b> — works with a limit</summary>

These agents load `SKILL.md` folders directly. Copy this whole folder to the place your agent reads:

- Gemini CLI, Antigravity CLI, Cursor, GitHub Copilot, OpenCode: `~/.agents/skills/loose-ends/` for personal use (`scripts/install.sh --target codex loose-ends` does this), or `<repo>/.agents/skills/loose-ends/` for one repository.
- Windsurf: `<repo>/.agents/skills/loose-ends/`.
- Cline: `<repo>/.cline/skills/loose-ends/`, `<repo>/.claude/skills/loose-ends/` or `~/.cline/skills/loose-ends/`.

**Limit:** The log scan reads only Claude Code and Codex session logs; other agents cover the current session.

</details>

<details>
<summary><b>Claude app (claude.ai)</b> — works with a limit</summary>

1. Zip this folder from a clone of the repo (the ZIP must contain the folder itself, with `SKILL.md` inside):
   ```bash
   cd plugins/agent-workflow/skills && zip -r loose-ends.zip loose-ends
   ```
2. Turn on code execution under **Settings → Capabilities**.
3. Open **Customize → Skills → + → Create skill → Upload a skill** and upload `loose-ends.zip`.

On Enterprise, an owner must first enable skills under Organization settings. The same upload works in Claude Cowork. Local `~/.claude/skills/` files do not sync to Claude.ai, so the upload is needed; or commit the folder to a project repository's `.claude/skills/`.

**Limit:** In the Claude app it can only go through the current conversation.

</details>

<details>
<summary><b>ChatGPT</b> — works with a limit</summary>

1. Skills in ChatGPT are in beta and available on Business, Enterprise, Edu, Teachers and Healthcare plans, not on personal Free, Plus or Pro plans. On Enterprise and Edu, a workspace admin must first turn skills on and allow skill uploading.
2. Zip this folder (the ZIP must contain the folder itself, with `SKILL.md` inside):
   ```bash
   cd plugins/agent-workflow/skills && zip -r loose-ends.zip loose-ends
   ```
3. Open the **Plugins → Skills** tab, choose **+ → Upload from your computer** and upload the ZIP. ChatGPT scans each upload and can mark it Needs Review or Blocked.

The web and desktop apps do not sync skills. Menu labels change, so OpenAI's [Skills in ChatGPT](https://help.openai.com/en/articles/20001066-skills-in-chatgpt) article is the source of truth. ChatGPT runs skills in a remote sandbox with no access to your local files, repo or local shell. On other plans, use Codex, which reads skill folders directly.

**Limit:** In ChatGPT it can only go through the current conversation.

</details>

<!-- install:end -->

## Contents

- `SKILL.md` — skill instructions and metadata.
- `scripts/loose_ends.py` — finds the notes and records what was settled (Python 3, standard library only).
- `tests/` — unit tests with made-up logs; run `python3 -m unittest discover -s tests` from this folder.
- `VERSION` and `CHANGELOG.md` — package version history.
