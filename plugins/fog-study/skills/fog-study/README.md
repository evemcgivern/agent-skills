# fog-study

[![MIT License](https://img.shields.io/badge/license-MIT-green.svg)](../../../../LICENSE) [![Version](https://img.shields.io/badge/version-0.1.0-informational.svg)](CHANGELOG.md)

[![Claude: Code full, app no](https://img.shields.io/badge/Claude-Code%20%E2%9C%94%20%C2%B7%20app%20%E2%9C%96-brightgreen)](../../../../README.md#compatibility) [![Codex / ChatGPT: Codex partial, ChatGPT no](https://img.shields.io/badge/Codex%20%2F%20ChatGPT-Codex%20%E2%97%90%20%C2%B7%20ChatGPT%20%E2%9C%96-yellow)](../../../../README.md#compatibility) [![Other agents: partial](https://img.shields.io/badge/Other%20agents-%E2%97%90-yellow)](../../../../README.md#compatibility)

Get through a big document in small pieces. Tick each one off. Stop when it is good enough.

## What it is for

| Part | What you get | The idea | Proof it works |
|---|---|---|---|
| Small pieces | One piece of a big document at a time | Small may be easier to start | [Expert opinion](https://www.psychologytoday.com/us/blog/aligning-for-growth/202611/activation-energy-and-the-difficulty-of-getting-started), no test. Nearby: [lessons in parts](https://doi.org/10.1007/s10648-018-9456-4) |
| Ticks you can see | A list that shows which pieces are done | See where you are | Not studied. Nearby: [tracking progress](https://eprints.whiterose.ac.uk/87431/1/bul%20Harkin%20raw%20FINAL.pdf) |
| "That counts as done" | A point to stop at, about 65% of your planned pieces | Permission to stop at good enough | Not studied. Against: [dropping flashcards](https://pubmed.ncbi.nlm.nih.gov/18286417/) |
| 10-minute check | One notification, 10 minutes in | Stop and notice where you are | Not studied. Nearby: [prompts](https://doi.org/10.1111/jcal.12650). Against: [phone alerts](https://pubmed.ncbi.nlm.nih.gov/26121498/) |
| Saved place | Start again where you stopped, in a later session | You do not have to hold your place in your head | Not studied. Nearby: [a plan to return](https://doi.org/10.1287/orsc.2017.1184), [clues](https://www.interruptions.net/literature/Altmann-CogSci04.pdf), [memory](https://doi.org/10.1037/a0032371) |
| Simpler | The current piece in plain words, when you are mentally tired and a long piece is too much | For overload: meant to give you less to read at once | Not studied. Mixed for AI plain text: [for](https://arxiv.org/abs/2505.01980), [against](https://www.medrxiv.org/content/10.64898/2026.08.05.26359773v1.full), [against](https://pmc.ncbi.nlm.nih.gov/articles/PMC12042776/) |

**Research on nearby ideas.** None of these studies tested fog-study or this tool. None tested tiredness from ADHD. Each one is about its own people and tasks.

- **Small pieces:**
  - [A review of 56 studies](https://doi.org/10.1007/s10648-018-9456-4) looked at lessons with words and pictures, cut into parts. It found small to medium gains in what people remembered and could use, and less mental load. People also took more time. Summary only.
  - [Expert advice](https://www.psychologytoday.com/us/blog/aligning-for-growth/202611/activation-energy-and-the-difficulty-of-getting-started): if a task is too much, break it into chunks. No test.
- **Ticks you can see:**
  - In [138 studies taken together](https://eprints.whiterose.ac.uk/87431/1/bul%20Harkin%20raw%20FINAL.pdf), people nudged to track their progress did better at reaching goals. It worked better when progress was written down or shared. Almost all were health goals, not studying. Summary and parts read.
  - [An advice page](https://www.simplypsychology.org/adhd-motivation.html) says ticking off done tasks can feel rewarding. No test.
- **"That counts as done":**
  - No study found on stopping at 65%.
  - The 65% mark came from [adhd-study-coach](https://github.com/itsAalaa7/adhd-study-coach), which gives no study for it.
  - Against: in [four flashcard tests](https://pubmed.ncbi.nlm.nih.gov/18286417/), people allowed to set aside cards they thought they knew learned a bit less. Summary only.
  - Nearby: [a review of 108 papers](https://research-repository.griffith.edu.au/server/api/core/bitstreams/313feccf-ca06-4f7b-9a15-af84ec282f79/content) found that people who chase the best choice often feel worse, though not always. It is about choosing, not stopping work, and does not show cause. Summary and parts read.
- **10-minute check:**
  - No study found on one check at 10 minutes.
  - Nearby: in [a review](https://doi.org/10.1111/jcal.12650) of computer lessons, students who got prompts to plan and check their own work did better than those who did not. Summary only.
  - Against: in [one study](https://pubmed.ncbi.nlm.nih.gov/26121498/), just getting a phone alert, without touching the phone, made people do worse on a task that needed close focus. Summary only.
- **Saved place:**
  - In [one paper with four studies](https://doi.org/10.1287/orsc.2017.1184), a quick plan for coming back to a stopped task helped people give their mind to the next task. It is about that next task, not about coming back. Summary only.
  - In [a lab study](https://www.interruptions.net/literature/Altmann-CogSci04.pdf), people were slow to restart after being interrupted. Clues seen just before the interruption helped. These were short interruptions, not days. Summary and parts read.
  - Why it may matter: reviews found weaker working memory (holding things in mind for a short time) in [children](https://pubmed.ncbi.nlm.nih.gov/22917740/) and [adults](https://doi.org/10.1037/a0032371) with ADHD than in others. The gap was large in children and medium in adults. They did not test a saved place, so they do not show that one helps. Summary only. Found through [adhd-study-coach's research page](https://github.com/itsAalaa7/adhd-study-coach/blob/main/RESEARCH.md).
- **Simpler:**
  - For: [4,563 adults](https://arxiv.org/abs/2505.01980) got a few more answers right with AI-simpler text (44.3% to 48.2%). The rewrites aimed to keep the facts, so this is not about shorter text. Not peer reviewed.
  - Against: [2,727 adults](https://www.medrxiv.org/content/10.64898/2026.08.05.26359773v1.full) read brain scan reports, half with an AI plain summary added. More felt they understood. Tested understanding did not change. Not peer reviewed.
  - Against: [AI summaries of medical papers](https://pmc.ncbi.nlm.nih.gov/articles/PMC12042776/) claimed more than the papers showed, far more often than expert summaries did.

Not medical advice.

## What you can say

| You say | What happens |
|---|---|
| `study FILE`, or `study` with pasted text | Cuts it into pieces, asks how many for now, and gives the first |
| "finished" | Ticks the piece and gives the next |
| "skip" | Moves on without a tick |
| "where am I?" | Shows the list (5 pieces at most) and the current piece |
| "simpler" or "explain like I'm 10" | Rewrites the current piece in plain words (needs brain-fog-horn) |
| "stop studying" | Ends the sitting. Ticks stay |
| "forget this document" | Removes that document's progress. In Claude Code it asks you first, unless your settings skip prompts. In Codex, your approval settings decide. |

**It also does this by itself:**

| When | What happens |
|---|---|
| You study a PDF, Word (`.docx`), Markdown or pasted text | It follows the headings, or cuts about every 5 minutes of reading |
| 10 minutes into a sitting | One notification (needs brain-fog-horn) |
| About 65% of your planned pieces are ticked | It says that counts as done. You stop or go on |
| You come back later | It keeps your place |

- A **sitting** is one round of study: the pieces you planned.
- "finished", "skip", "where am I?" and "stop studying" count only while a sitting is open, as the whole message.
- These words stop counting after 60 idle minutes. Your ticks stay. Say `study FILE` to go on.
- If the agent still runs "finished" then, it ticks the piece you were shown and closes the sitting.
- **65%** is rounded up (2 of 3). A skipped piece still counts as planned. It says this once.

**"simpler".** With the first piece, when brain-fog-horn is installed, you see: `Too hard to get through? Say "simpler". Check the original before you act on it.` It rewrites the current piece, not the last answer. Shorter text can drop details.

**How it works:** see the [Claude Code diagram](docs/architecture.svg) and the [Codex diagram](docs/architecture-codex.svg). Both also come as a page you can download: [Claude Code](docs/architecture.html), [Codex](docs/architecture-codex.html).

fog-study has had one live try, and much was not seen. Not medical advice. Not clinically tested.

**Needs brain-fog-horn** for the 10-minute check and for "simpler". Without it the rest still works. To add it: `claude plugin install brain-fog-horn@evemcgivern-skills`. Use its newest version: see [Known limits](#known-limits).

## Quick install

You need Python 3.

**Claude Code** (terminal): install both, then start a new session.

```bash
claude plugin marketplace add evemcgivern/agent-skills
claude plugin install fog-study@evemcgivern-skills
claude plugin install brain-fog-horn@evemcgivern-skills
```

**Codex** (the live try used brain-fog-horn as a plugin, not a copy): copy both from a clone of the repo, then start a new session.

```bash
git clone https://github.com/evemcgivern/agent-skills.git && cd agent-skills
scripts/install.sh --target codex fog-study brain-fog-horn
```

Then say `study FILE`.

## Pictures

Each piece gets one or two sentences that tie it to something you love or know well, and the sentences build up into one picture.

- The first time, it asks for two or three things. Say "no thanks" and it does not ask again.
- It is on from the start. Say "plain pieces" to turn it off, and "pictures on" to bring it back.
- Say "different picture" to use another of your things, "change my interests" to replace them, or "forget my interests" to delete them. After that, it asks again at your next sitting.
- A picture is a comparison, not what the document says. It can mislead. Check the document before you act on it.
- Proof it works: not studied here.

## What it reads, writes, changes and deletes

- The scripts have no network code. They send nothing.
- **The document itself goes to your model provider** when the agent reads it. So do the things you say you love, and the saved pictures. So do the headings, titles and file path the script prints, such as its `File:` line.
- Files are kept in `~/brain-fog-horn`, or the folder `BRAIN_FOG_HORN_DIR` names. brain-fog-horn uses the same folder.
- The progress files never hold the text of a document. They do hold its path or title and its piece headings, as plain text.
- With pictures, they also hold what you said you love or know well, and a short comparison for each document. The comparison is written from the document, so it can show what the document is about.

| Kind | What | Who, and when |
|---|---|---|
| **Create** | The data folder | The script, if it is missing |
| **Create** | `study-<key>.json`, one for each document: its path or title, a fingerprint of the file, each piece's heading and where it starts, and the ticks | The script, when the document is cut |
| **Create** | `study-sitting.json`: the open sitting (which document, which pieces, skips, the time of your last step) | The script, when a sitting starts |
| **Create** | `study-pictures.json`: your two or three things, and whether pictures are on | The script, when you answer the question or turn pictures off or on |
| **Create** | Lock files (`.lock`) and temporary files (`.study-*.tmp`) | The script, at each save. Gone a moment later |
| **Create** | Python's cache folder, `__pycache__`, beside the scripts | Python, when the agent runs the script |
| **Read** | The document you name | The agent, with its own file tools |
| **Read** | The file in the `File:` line, printed under each piece | The agent, to say what the piece covers, also in a new session |
| **Read** | The file's bytes, only to make its fingerprint (this shows if it changed) | The script |
| **Read** | The text of a `.docx` file. It prints it for the agent and keeps none of it | The script |
| **Read** | Its own progress files and `study-sitting.json` | The script, as you go |
| **Read** | Its other `study-*.json` files, and whether their old paths still exist | The script, to find a file you moved |
| **Read** | Every message you send, to spot four whole phrases. Messages are not stored | The hook (Claude Code plugin) |
| **Read** | `study-sitting.json` when you say one of the four. For "skip", also brain-fog-horn's `focus.json` | The hook |
| **Update** | `study-<key>.json`: ticks, new pieces, a new fingerprint, the picture so far | The script |
| **Update** | `study-sitting.json` | The script, as you go. A new sitting replaces the old one |
| **Update** | brain-fog-horn's `focus.json` | brain-fog-horn's timer pane, at 10 minutes, so its check-in waits |
| **Update** | A moved file's progress goes to its new path (the file under the old name is removed) | The script, when it finds the same file moved |
| **Delete** | `study-<key>.json` | "forget this document", or "Forget it" or "Cut it again" on a fully ticked document. All run `forget`, which asks first in Claude Code |
| **Delete** | Your things and every saved picture (the entries, not the files) | "forget my interests". It runs without a permission prompt |
| **Delete** | Lock and temporary files | The script, after each save. A lock older than 30 seconds is cleared |
| **Delete** | `study-sitting.json` | "stop studying", the last piece, cutting or forgetting that document, or your next study phrase after 60 idle minutes |
| **Write** | `<file name> notes.md` next to the document, or in the current folder for pasted text. See [Notes](#notes) | The agent, with its own file tools |
| **Run** | `study.py` `check`, `cut`, `keep`, `text`, `sit`, `finished`, `skip`, `where`, `stop`, `pictures` | The agent. 30 command forms are pre-approved in Claude Code: these 10, each with `python3`, `python` and `py -3`. They run without a permission prompt. `text` can read any `.docx` you or the agent names |
| **Run** | `study.py forget` | The agent. Not pre-approved in Claude Code, so it asks you first there, unless a mode or allow rule skips prompts. In Codex, your approval settings decide. |
| **Run** | `study_hook.py`, with `python3`, `python` or `py` | The Claude Code plugin, on every message |
| **Run** | brain-fog-horn's `fog.py focus --check`, which opens a pane and sends the notification | The agent, once for each sitting. See [brain-fog-horn](../../../brain-fog-horn/skills/brain-fog-horn/README.md#what-it-reads-writes-changes-and-deletes) |

The hook writes nothing. It never blocks or changes a message.

**To remove everything:** uninstall the plugin. Then delete the `study-*` and `.study-*` files in the data folder. Leave the rest if you use brain-fog-horn. Notes files stay next to your documents. Delete them yourself.

## Reading a piece

The text of each piece is shown in the chat, under its title. You read it there. This has had no live try.

## Notes

Notes are on from the start. You type nothing extra.

- Ask anything about the piece. The answer comes from the document, in plain words. Anything else is marked "(not from the document)".
- Say what it means in your words, or just say "finished". Nothing is graded.
- Your questions, the answers and your own words are added to `<file name> notes.md`, next to the document. For pasted text, it is in the folder you are in.
- If you neither ask nor say anything about a piece, nothing is added.
- It only adds to a notes file that it started.
- "no notes" turns notes off, "notes on" turns them on. A new conversation starts with notes on.

The agent writes this file with its own file tools, so it may ask your permission. The file can hold words from the document. Tried once in Claude Code: a question and its answer were saved to a new notes file. Saving your own words, adding to an existing file and "no notes" have not been tried.

## Check-ins during a sitting

brain-fog-horn's check-ins can also appear during a sitting. A "skip" right after one closes the box and leaves the piece. When the 10-minute notification is sent, brain-fog-horn's check-in waits a full interval, and the pane says: Answer in chat: "where am I?".

If another timer is already open, no 10-minute check starts, and the agent says so.

## Install

<!-- install:begin -->
Pick your platform. Steps expand below. The [Install section of the collection README](../../../../README.md#install) has the full guide.

<details>
<summary><b>Claude Code (terminal CLI)</b> — recommended</summary>

```bash
claude plugin marketplace add evemcgivern/agent-skills
claude plugin install fog-study@evemcgivern-skills
```

The `fog-study` plugin holds this skill and its hooks and commands. Run it as `/fog-study:fog-study`. Inside a session, the same thing is `/plugin marketplace add evemcgivern/agent-skills`, then `/plugin install fog-study@evemcgivern-skills`.

Update later with `claude plugin marketplace update evemcgivern-skills`, then `claude plugin update fog-study@evemcgivern-skills`.

To install only this skill, copy it from a clone of the repo:

```bash
git clone https://github.com/evemcgivern/agent-skills.git && cd agent-skills
scripts/install.sh fog-study   # into ~/.claude/skills/fog-study
```

Add `--project <repo-path>` for one repository only, or `--force` to replace a copy you already have.

</details>

<details>
<summary><b>Claude Code desktop app: not supported</b></summary>

Version 1 is for the command line (CLI) only.

Use the terminal CLI instead.

</details>

<details>
<summary><b>Codex CLI</b> — works with a limit</summary>

```bash
git clone https://github.com/evemcgivern/agent-skills.git && cd agent-skills
scripts/install.sh --target codex fog-study   # into ~/.agents/skills/fog-study
```

Add `--project <repo-path>` to install into that repository's `.agents/skills/fog-study/` instead. Or copy this folder by hand to `~/.agents/skills/fog-study/`, or `.agents/skills/fog-study/` in a repository; keep every file in it together. Start a new session and invoke the skill by name. See the [Codex skills docs](https://developers.openai.com/codex/skills-and-plugins).

**Limit:** Tried once in Codex, on one Mac, from a copied skill folder. A copied skill folder turns on no hooks, so the study phrases work through the skill only.

The name is `$fog-study`. Install brain-fog-horn too for the 10-minute check. Its notification has not been seen.

</details>

<details>
<summary><b>Other agents, command line only: Gemini CLI, Antigravity CLI, OpenCode, Cline</b> — works with a limit</summary>

Copy this whole folder to the place your command-line agent reads. Editor extensions and desktop apps are not supported.

- Gemini CLI, Antigravity CLI, OpenCode: `~/.agents/skills/fog-study/` for personal use, or `<repo>/.agents/skills/fog-study/` for one repository.
- Cline CLI: `<repo>/.cline/skills/fog-study/` or `~/.cline/skills/fog-study/`.

**Limit:** Not yet tested in these agents. A copied skill folder turns on no hooks.

</details>

<details>
<summary><b>Claude app: not supported</b></summary>

The Claude app has no access to your local files.

Use Claude Code or Codex on your computer instead.

</details>

<details>
<summary><b>ChatGPT: not supported</b></summary>

ChatGPT has no access to your local files.

Use Claude Code or Codex on your computer instead.

</details>

<!-- install:end -->

## Optional: the study hook in Codex

This is not tested. Codex on Windows is not supported. Install the skill first. Without the hook, the phrases still work through the skill.

Add this to `~/.codex/hooks.json` (or `hooks.json` under `CODEX_HOME`). If the file already has `UserPromptSubmit`, add the inner entry to that list. Replace the path with the full path of your installed skill folder.

```json
{
  "hooks": {
    "UserPromptSubmit": [{"hooks": [{"type": "command", "command": "python3 -I \"/full/path/to/fog-study/scripts/study_hook.py\"; exit 0", "timeout": 5}]}]
  }
}
```

Run `/hooks` and approve it. To remove it, delete that entry.

## Credits

Ideas come from these two projects, both MIT License. No code was copied.

- [adhd-study-coach](https://github.com/itsAalaa7/adhd-study-coach)
- [llm-driven-interactive-mind-map](https://github.com/PhysiologicAILab/llm-driven-interactive-mind-map)

## Known limits

- **Other agents** are not tried.
- **Windows, WSL and Linux** are not tried.
- **Word files:** only `.docx`. Not read: images, footnotes, headers and footers, comments, list numbers, and text marked Hidden. Text hidden another way, such as by a style, is still read.
- **Pasted text** is kept under its title and not checked. Different text under the same title resumes the old pieces.
- **Moved and edited:** a file that was both moved and changed starts fresh. So does a copy.
- **Pictures:** the phrases such as "plain pieces" work through the skill, not the hook. Pictures have not had a live try.
- **One sitting at a time,** shared by all sessions. "finished" typed in another session sends the agent a note, which it may ignore.
- **Two sessions** ticking the same document at once can lose one tick.
- **brain-fog-horn 0.3.0:** the 10-minute check starts, but check-ins do not wait at 10 minutes, and a "skip" that closes a check-in box can also skip a piece.
- **PowerShell** commands are not pre-approved and ask first.
- The agent follows the skill's instructions, so a step can be missed.
