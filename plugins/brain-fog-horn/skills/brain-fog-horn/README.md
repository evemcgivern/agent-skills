# brain-fog-horn

[![MIT License](https://img.shields.io/badge/license-MIT-green.svg)](../../../../LICENSE) [![Version](https://img.shields.io/badge/version-0.3.0-informational.svg)](CHANGELOG.md)

[![Claude: Code full, app no](https://img.shields.io/badge/Claude-Code%20%E2%9C%94%20%C2%B7%20app%20%E2%9C%96-brightgreen)](../../../../README.md#compatibility) [![Codex / ChatGPT: Codex partial, ChatGPT no](https://img.shields.io/badge/Codex%20%2F%20ChatGPT-Codex%20%E2%97%90%20%C2%B7%20ChatGPT%20%E2%9C%96-yellow)](../../../../README.md#compatibility) [![Other agents: partial](https://img.shields.io/badge/Other%20agents-%E2%97%90-yellow)](../../../../README.md#compatibility)

brain-fog-horn is a memory aid for people who lose their place while AI sessions run. It saves ideas, shows what waits on you, and never stops you. It works in Claude Code and, in part, in Codex.

Save an idea the moment you have it. See what waits on you across your Claude Code and Codex sessions. The tool notes, shows and tidies its own list, and opens a break or timer pane when you ask. You are always in control.

**What it does**

- **Catches ideas:** type `idea: ...`
- **Finds your place:** "where was I?"
- **Shows what is still running:** "what's still open?" (Claude Code)
- **Starts work you don't watch:** `/fog-bg TASK`, or `/fog-bg --repo NAME TASK` for another project (Claude Code)
- **Picks your top 3:** "show my top 3"
- **Helps you choose:** "decide on #12, #15" and "show me the plan"
- **Asks the decisions waiting on you, in 3 options each:** [`/options`](#options)
- **Says it again in plain words:** ["simpler"](#simpler)
- **Nudges a pause:** "check in every 45 minutes", then "take a break"
- **Offers a [break](#breaks):** `/fog wakeup` (a moving dot or a maze) or `/fog cards`. No study tested it. Tried once on a Mac
- **Helps you [stop and switch](#focus):** `/fog focus 25 then TEXT`, or `/fog tiny TASK`. No study tested it. Tried once on a Mac
- **Walks you through a [cleanup](#cleanup-walk):** `/fog cleanup`
- **Keeps its own answers short:** topic first, 5 bullets at most
- **Shows each step as you go, if you ask:** ["show the plan as you go"](#show-the-plan-as-you-go)
- **Has a study companion:** [fog-study](../../../fog-study/skills/fog-study/README.md) gives you a big document in small pieces, with ticks

Version 1 is for the command line (CLI) only.

**New: simpler.** Say `simpler` when you are mentally tired and a long answer is too much. You get the last answer again, shorter and in plain words.

- Claude Code: `/fog simpler`. Codex: `$fog simpler`.
- For overload: meant to give you less to read at once. Not studied.
- Seen once, in Claude Code, as `/fog simpler` with no text. See [Simpler](#simpler).
- Before: "The rollout is gated on the completion of upstream dependency resolution, pending sign-off."
- After: "We start when the other parts are ready. Someone still has to say yes."

> **None of this is medical advice.** That covers the tool, its messages and this README. It is not clinically tested. It does not diagnose or treat anything. Take symptoms or sleep changes to a clinician.

## What it is for

| Part | What you get | The idea | Proof it works |
|---|---|---|---|
| Ideas, board, top 3, next steps | One place to see where you were | Write it down. Keep lists short | Thin. See below |
| Check-ins | A question about your energy | Spot your good hours | Weak: [one advice page](https://www.simplypsychology.org/adhd-motivation.html) |
| Dot, maze, cards | Something else to do for a moment | Change what you are doing | No study found |
| Stop time | A signal, and the next thing to do | Pick the next thing early | No study found for ADHD |
| Tiny steps | One small step at a time | Small may be easier to start | [Expert opinion](https://www.psychologytoday.com/us/blog/aligning-for-growth/202611/activation-energy-and-the-difficulty-of-getting-started), no test |
| Cleanup | Keep or close old items | Keep the list fresh | No study found |
| Simpler | The last answer in plain words, when you are mentally tired and a long answer is too much | For overload: meant to give you less to read at once | Not studied. [Mixed results for AI plain text](#simpler) |

- **Next steps:** [one paper](https://doi.org/10.1287/orsc.2017.1184). Only its summary was read.
- **Short lists:** [an expert's advice](https://www.simplypsychology.org/adhd-motivation.html). Not tested.
- **Ideas and board:** no study found.
- **Dot, maze, cards:** no study found that they help with sleepiness. [One small study](https://pubmed.ncbi.nlm.nih.gov/31101139/) used a different video game.
- **Tiny steps:** no study found for ADHD.

More: [tip sources](SOURCES.md) and [what the research says](https://github.com/evemcgivern/agent-skills/blob/main/docs/superpowers/specs/2026-12-07-fog-breaks-design.md#what-the-research-says). Not medical advice.

**Start here:** [install it](#install), then type `idea: try brain-fog-horn`. With the Claude Code plugin, a [hook saves it](#idea-messages). If another phrase does not start the skill, use [setup A or B](#optional-have-it-in-every-session).

**How it works:** see the [Claude Code architecture diagram](docs/architecture.svg) and the [Codex architecture diagram](docs/architecture-codex.svg). In Codex only `$fog` breaks, cards and the timer were tried live. Each shows you, the app, the skill, your files, the session logs, the question tool and the pane window for breaks and the focus timer, which opens from the script and can send a notification back to you. The pane features had one live try, in macOS Terminal. The diagrams mark what was not tried.

**Jump to:** [Install](#quick-install) · [What it touches](#what-it-reads-writes-changes-and-deletes) · [What you can say](#what-you-can-say) · [Examples](#what-it-looks-like-example-output) · [Breaks](#breaks) · [Focus](#focus) · [FAQ](#faq) · [Known limits](#known-limits)

## Quick install

Pick your tool.

<details>
<summary>Claude Code CLI (terminal, not the desktop app)</summary>

For the Claude Code CLI in a terminal. The desktop app is not supported.

**Before you start:** you need Claude Code and Python 3. To check, run `claude --version` and `python3 --version` in a terminal.

1. Add the marketplace: `claude plugin marketplace add evemcgivern/agent-skills`
2. Install the plugin: `claude plugin install brain-fog-horn@evemcgivern-skills`
3. Start a new session: `claude`
4. Check that it works. Type `idea: try brain-fog-horn`. You should see `IDEA SAVED`.
5. Tidy up the test. Say `drop idea` and pick that line.

Already inside a session? Type `/plugin marketplace add evemcgivern/agent-skills`, then `/plugin install brain-fog-horn@evemcgivern-skills`. Then start a new session.

**Update:** run `claude plugin marketplace update evemcgivern-skills`, then `claude plugin update brain-fog-horn@evemcgivern-skills`. Start a new session.

**Remove:** run `claude plugin uninstall brain-fog-horn@evemcgivern-skills`. Your notes stay in the `brain-fog-horn` folder in your home folder. Delete that folder to remove them too.

</details>

<details>
<summary>Codex CLI (terminal)</summary>

In Codex, only `$fog wakeup`, `$fog cards` and a focus timer were tried, once, from a copied skill in Full Access. There is no marketplace install for Codex here, so you copy the skill from the repo.

**Before you start:** you need Codex, Git and Python 3.

```bash
git clone https://github.com/evemcgivern/agent-skills.git && cd agent-skills
scripts/install.sh --target codex brain-fog-horn
```

Start a new session. Type `$bfh` or `$fog` and then your words, for example `$fog give me a tip`. The full name is `$brain-fog-horn`.

**Remove:** delete the folder `.agents/skills/brain-fog-horn` in your home folder. The `$bfh` and `$fog` files are inside it. Your notes stay in the `brain-fog-horn` folder in your home folder. Delete that folder to remove them too. If you added optional setup, undo it too.

For another agent, see [Install](#install).

</details>

## What it reads, writes, changes and deletes

Everything stays on your computer. **The scripts send nothing over the network.** They have no network code and do not call `curl` or `wget`.

Your chat still goes to your model provider, as any chat does. That covers your messages, the notes the hooks send the agent (sometimes with topic names), and anything the agent reads for you, such as `/bfh summarize`.

**The data folder** is `~/brain-fog-horn`, or the folder `BRAIN_FOG_HORN_DIR` names. Give it a folder of its own.

| Kind | What | Who, and when |
|---|---|---|
| **Create** | The data folder | The script, if it is missing |
| **Create** | `ideas.md` and `board.md` | The script, at the first idea or board line |
| **Create** | `settings.json`, `focus.json`, `numbers.json`, `hidden.json`, `not_today.json` | The script and hooks, the first time each is needed |
| **Create** | `wakeup.json`, `tiny.json`, pane files and launcher files | The script, for breaks, timers and tiny steps. See the next table |
| **Create** | Lock files (`.lock`, `.lock.break`) and temporary files (`.tmp`) | The script and hooks, at each save. Gone a moment later |
| **Create** | Python's cache folder, `__pycache__`, beside the scripts | Python, the first time it runs a script |
| **Create** | A "needs your OK" line on the board | The permission hook, when a session asks for permission |
| **Create** | A line under "Waiting on you" | The agent, by itself, when it asks you to do something that will wait |
| **Create** | One idea line, `Decided: ...` | The agent, when you pick "Save" after "decide on" |
| **Create** | A new empty file (Linux only), in `~/Documents`, or the home folder if there is none, under a new name | The agent, only when you say "help" in tiny steps, to open a blank document |
| **Read** | Every message you send, and messages Claude Code sends itself | The plugin's hooks, to spot `idea:`, `next:`, answer words and phrases. Other messages are not stored |
| **Read** | Claude Code session logs in `~/.claude/projects` (or `CLAUDE_CONFIG_DIR`) and Codex logs in `~/.codex/sessions` (or `CODEX_HOME`) | The board, top 3, session lists and check-ins. The permission hook reads one log for its title. It keeps only a topic, a folder and the last question. A Codex topic is your first message, cut to 60 characters |
| **Read** | The last 8 messages of one session you name | Only `/bfh summarize`. Nothing is saved |
| **Read** | `.git` files in your project folder | The script and hooks, to name your project |
| **Read** | Its own files in the data folder | The script and hooks |
| **Read** | `focus.json` | Also fog-study's hook, if installed, when you say "skip" in a study sitting |
| **Read** | Claude Code and Codex config files: `settings.json`, `CLAUDE.md`, `hooks.json`, `config.toml`, `AGENTS.md`, `AGENTS.override.md` | Only `/fog cleanup`, to say what is on. It changes none of them |
| **Read** | Each item in "decide on": a file, or a GitHub issue with `gh issue view` | The agent, read only. `gh` uses the network |
| **Update** | `ideas.md` and `board.md`: new lines, closed lines | The script, when you save, or say done, dropped or not today. Closed lines stay in the file |
| **Update** | A linked `ideas.md` or `board.md`, for example in an Obsidian vault | The script writes to the file the link points to. Its lock and temporary files go next to that file |
| **Update** | `settings.json` | The script, when you change top 3, check-ins, focus sound or motion |
| **Update** | `focus.json`, `numbers.json`, `hidden.json`, `not_today.json` | The script and hooks, as boxes, numbers and closed or hidden items change |
| **Update** | `focus.json`: the time of the last check-in | The check timer pane (fog-study uses it), at time up, so a check-in waits |
| **Update** | `focus.json`: which session closed a check-in box, and when | The message hook, only for "no", "skip", "ignore" or "ignore it" within 10 minutes of the box. A later one still closes the box, and nothing is noted |
| **Update** | A pane file | The pane writes its own state and times. The message hook marks `missed_shown`, so a missed time-up line shows once |
| **Update** | A broken `focus.json` (it starts with `{` but is not valid JSON) | Renamed to `focus.json.damaged` (numbered if taken), and a new one starts. Not in `~/.claude` or `~/.codex` |
| **Update** | The Terminal window the tool opened for a timer (macOS) | When the timer closes, the pane clears the window and what scrolled off it |
| **Update** | Keyboard and mouse input in the pane | Raw keys and mouse while the pane runs (on Windows, the console mode). Put back when it closes. No terminal setting is changed |
| **Update** | Your files or project | Only the agent, after you pick "Do" in "decide on", with your usual permission prompts |
| **Delete** | Its own "needs your OK" lines | The permission hook, when the prompt clears, and only if you did not edit the line |
| **Delete** | Lock and temporary files | The script and hooks, right after each save |
| **Delete** | Old entries in its `.json` files | Numbers after 14 days off the board. "Not today" marks after that day. Sessions looked at after 3 days. A top 3 suggestion after 1 hour |
| **Delete** | Pane files, launcher files and `tiny.json` | See the next table |
| **Run** | `claude agents --json` | The script, for "where was I?" and "what's still open?" |
| **Run** | `claude --bg`, with your task as the new session's first message | Only when you type `/fog-bg`. The new session sends it to your model provider. In a git project this adds a worktree under `.claude/worktrees` and a `worktree-` branch, which stay until you remove the session with `claude rm` |
| **Run** | `git`, to check the project and its uncommitted changes | Only `/fog-bg` |
| **Run** | A program that opens a pane or window: `tmux`, `osascript`, `open`, `wezterm`, `kitty`, `wt.exe`, `cmd.exe` (with `wsl.exe` inside WSL), `gnome-terminal`, `konsole`, `x-terminal-emulator` or `xterm` | The script, only for a break or timer, and only if the program is there. The older Windows console gets a new window with no helper program |
| **Run** | Python with `pane.py`, in the new pane | The pane or launcher. On macOS the launcher also sets the window size |
| **Run** | A notification or chime: `osascript`, `afplay`, `powershell.exe`, `notify-send`, `gdbus`, `canberra-gtk-play` or `paplay` | The timer pane, at time up or when you close it early. The chime only with "focus sound on" |
| **Run** | Bring the timer forward: `open -a Terminal`, `tmux`, `kitty`, `wezterm`, or a terminal code | The timer pane, at time up |
| **Run** | `open -a APP` (macOS), `start` with an app name (Windows), or `xdg-open` on a new empty file (Linux) | The agent, only when you say "help" in tiny steps. The host usually asks before that command runs, but not in modes that skip prompts (Claude Code auto or bypass mode or an allow rule, Codex Full Access) |

**Breaks, timers and tiny steps** add these files to the data folder:

| File | What it holds | What removes it |
|---|---|---|
| `pane-<id>.json`, one for each break or timer pane | The "then" text, a copy of the project's newest next step, the kind of pane, minutes, times, sound and still choices, and the pane's process number | The pane, when it closes. After a crash, the next `fog.py` command. For a pane that never opened, the first `fog.py` command more than 10 minutes later. Replacing a timer removes the old one |
| `pane-<id>.command`, `.cmd` or `.sh` | The pane command only (on macOS also a line that sizes the window). In iTerm there are two | Removed with its `pane-<id>.json` |
| `wakeup.json` | Which game is next | Nothing. It stays until you delete it |
| `tiny.json` | The "good enough" line and the current step | "stop steps", or the agent when good enough is reached |
| `focus_sound` and `motion` in `settings.json` | Two on or off choices | Nothing. Each stays until you change it |

**How long it keeps things**

- `ideas.md`, `board.md`, `settings.json`, `wakeup.json` and `hidden.json` stay until you delete them. Closed ideas and board lines stay too.
- The time-up notification holds your "then" text. Your system may keep it in its notification list.
- macOS may ask once for permission to control the terminal or to show notifications. If opening is refused, the tool says nothing opened. If a notification fails, the pane says it could not be sent. The tool knows only that the system took a notification, not that you saw it.

**Never**

- It never runs your words. They are stored and shown as text. `back` prints a command to reopen a session. You run it, not the tool.
- It never approves or denies a permission prompt. Its own script is [pre-approved](#no-permission-prompt-for-the-plugins-own-script).
- It never writes Claude Code or Codex settings.
- It never opens a link from a tip.

**To remove everything:** uninstall the plugin, delete the data folder, and undo any optional setup. `__pycache__` sits inside the skill folder, so it goes with it.

More: [Your files](#your-files) and [Permission prompts](#permission-prompts).

## What you can say

<details>
<summary>Show all phrases</summary>

There is no command to learn. Type these phrases in your own words, in Claude Code or Codex. For ideas and the board, the tool only notes, shows and tidies its own list. The break and focus rows also open a pane. It never stops you.

With the Claude Code plugin you can also put `/bfh` or `/fog` in front of any phrase, for example `/fog give me a tip`. It means the same as the phrase alone. The long names `/brain-fog-horn:bfh` and `/brain-fog-horn:fog` work too. They are two small shortcut skills in the plugin that hand over to this one, and Claude does not start them on its own. Tried with `claude -p` on Claude Code 2.1.337: `/fog`, `/bfh` and `/brain-fog-horn:fog` each ran, with one tip box. The interactive window is not tried with these skills. In Codex, `$bfh` and `$fog` stand for `$brain-fog-horn` (not tried in Codex).

> **`/brain-fog-horn:bfh summarize` reads the text of a session.** This is the one place the tool passes on several messages of a session. Everywhere else it keeps only a topic and the last question a session asked. For a Codex session, the topic is your first message, cut to 60 characters. Summarize reads the last 8 messages of the one session you name, cut to 700 characters each and 4,000 in all. That text can hold private notes, client details or keys. It goes to Claude in your current session, so it goes to your model provider. Nothing is saved. Do not summarize a session that holds anything you would not show Claude again.

Some words work only as the **whole message**, and only right after a box. This is marked "after a box" in the table.

| **Area** | **Command** | **What it does** | **Technique** |
|---|---|---|---|
| Save ideas | `idea: TEXT` | Saves the idea at once. You see `IDEA SAVED`. The same open idea is not saved twice. The plugin saves it even before the agent answers | Writing things down. Evidence: a review of memory aids, not ADHD-specific |
| Save ideas | "save that idea" | Saves the idea you just talked about | Writing things down. Evidence: a review of memory aids, not ADHD-specific |
| Save ideas | `next: TEXT` | Saves one line as the next step for this project, for example `next: open the intake form`. It is saved at once, like an idea, and you see `NEXT STEP SAVED`. Your top 3 (one line per row) and the box that pulls you back to a project show the newest next step. Saying "done for today", "signing off", "bye" or "goodnight" as a whole message shows a small reminder box, and so do the check-in boxes. With check-ins off, it never reminds you by itself | Writing the next step before you stop. Evidence: one paper with four studies (Leroy and Glomb 2018), only the summary was read here |
| See ideas | "show my ideas" | Shows your open ideas. The newest 5 show first | (controls) Writing things down |
| See ideas | "show every idea" | Shows the whole list | (controls) Writing things down |
| Board | "where was I?", "what was I doing?", "I'm lost", "what next?", "refresher", "catch me up" or "sort me out" | Shows the board, then asks one question: where to pick up | Planning your return after a switch. Evidence: one paper with four studies, only the summary was read here, weak fit |
| Board | "where did I get to?", "I've lost the plot", "I'm all over the place", "bring me up to speed", "fill me in" and similar | Same as "where was I?", in British phrasings. Also works: "where am I up to?", "I've lost my thread", "I'm all over the shop", "I'm in a muddle", "give me the gist" | Planning your return after a switch. Evidence: one paper with four studies, only the summary was read here, weak fit |
| Board | "what's waiting on me?" or "show the board" | Shows the board: what needs you now. With the plugin, it then asks where to pick up | Seeing what is open. Awareness only |
| Board | "show the whole board" | Shows every group, also finished sessions. Questions that waited 3 days or more stay a count line | (controls) Seeing what is open |
| Board | "show the older questions" | Shows questions that have waited 3 to 14 days | (controls) Seeing what is open |
| Board | "/brain-fog-horn:bfh summarize 1" or "/brain-fog-horn:bfh summarize sign-up form" | Reads the last messages of that session and gives a short plain summary: what it is, where it stopped, your next step. If your words fit more than one session, it lists each with its start time (such as "9 days ago, 2:15 pm") and short title, and you pick one. The summary opens with that session's title. `fog` works in place of `bfh` | No research behind it |
| Top 3 | "show my top 3" | Shows your top 3 for today, or a suggestion if you have none. With the plugin, the hook draws the box, so no permission prompt appears | A short list with the top 2 or 3 marked. Evidence: expert opinion |
| Top 3 | "yes" (after a box) | Keeps the 3 that the box suggested | (controls) A short list with the top 2 or 3 marked |
| Top 3 | "2,1,3" (after a box) | Keeps the same 3 in your order | (controls) A short list with the top 2 or 3 marked |
| Top 3 | "ignore" (after a box) | No top 3 today. After "change", it keeps the saved list | (controls) A short list with the top 2 or 3 marked |
| Top 3 | "change" (after a box) | Shows new suggestions. Your saved list stays until you answer. After a "show my top 3" box, the agent does this, not the hook | (controls) A short list with the top 2 or 3 marked |
| Top 3 | "change my top 3" | Does the same as "change", at any time. With the plugin, the hook draws the box | (controls) A short list with the top 2 or 3 marked |
| Top 3 | "go back" (after a box that says "Your #1 is:") | Shows how to reopen that item's session | (controls) A short list with the top 2 or 3 marked |
| Top 3 | "top of mind: launch, taxes" | Saves up to 3 things. Items that mention one go first in a suggested top 3 | No source listed |
| Top 3 | "show top of mind" or "clear top of mind" | Shows or clears that list | No source listed |
| Top 3 | "stop showing my top 3" | Turns the top 3 off | (controls) A short list with the top 2 or 3 marked |
| Top 3 | "turn on my top 3" | Turns it on again | (controls) A short list with the top 2 or 3 marked |
| Check-ins | "check in every 45 minutes" | Turns check-ins on. Use 5 to 600 minutes | Noticing your energy through the day. Evidence: weak |
| Check-ins | "stop check-ins" | Turns check-ins off | (controls) Noticing your energy through the day |
| Check-ins | "low" (after a box) | Shows a still picture of a clock, then "A short break may help", and one small thing that is waiting. The clock is only decoration: this box runs no timer | Noticing your energy through the day. Evidence: weak |
| Check-ins | "medium" (after a box) | Shows "Look away from the screen for 15 to 30 seconds. Then carry on." Then `Or say "cards".` It does not suggest a break | No research behind it |
| Check-ins | "high" (after a box) | Shows a small sun, then your longest-waiting item and "Or pick your own." With nothing waiting, only "Good energy." The sun is only decoration | No research behind it |
| Check-ins | "break" or "take a break" (after a box) | Shows the BREAK TIME box. It also works once, as your very next message after you answered "low", "medium" or "high" | Short breaks. Evidence: mixed, tiredness eases a little |
| Check-ins | "no", "skip", "ignore" or "ignore it" (after a box) | Closes the check-in box. Nothing else shows. Within 10 minutes of the box, the session id and the time are noted. Later, nothing is noted | (controls) Noticing your energy through the day |
| Close things | "done 2" | Closes item 2, the number the board showed | Checking items off. Evidence: expert opinion |
| Close things | "not today 2" | Hides item 2 until tomorrow. Nothing is deleted | No research behind it |
| Close things | "that one's done" | Closes the item you just talked about | Checking items off. Evidence: expert opinion |
| Close things | "drop idea" | Drops an idea you no longer want | Discarding. No source listed |
| Close things | "waiting on NAME for THING" | Adds a line under "Waiting on someone else" | Writing things down. Evidence: a review of memory aids, not ADHD-specific |
| Sessions | "what's still open?" or "what's still active?" (Claude Code) | Lists the Claude Code sessions that are open now, from `claude agents --json`: blocked first, idle last. "where was I?" also shows them under OPEN NOW | (controls) Seeing what is open |
| Sessions | "list my sessions" | Shows recent sessions and what they need | (controls) Seeing what is open |
| Sessions | "list the last two weeks of sessions" | Shows sessions of the last 14 days | (controls) Seeing what is open |
| Sessions | "list every session" | Shows the whole of a list that stopped at 5 | (controls) Seeing what is open |
| Sessions | `/fog-bg TASK` or `/fog-bg --repo NAME TASK` (Claude Code only) | Starts a named background session for the task. The agent picks the name. `--repo` starts it in another git project, found by folder name beside this folder or above it, or by full path. Claude Code must already trust that folder. In a git project it works in its own worktree, from your current commit. It does not see uncommitted changes. See your background sessions with `claude agents`. A "don't merge" in the task is an instruction, not a block | No source listed |
| Decide | "decide on #12, #15 and #20" | Looks each one up, reads only. Then asks one question per item, 4 at most at a time. Each opens with a plain sentence on what it is and what happens if it waits. You get 3 options, the best one first, and "Other". Then, if a pick means work now, it asks: do those, save the list for later, or nothing. No work starts until you pick. | Plain words in place of numbers, so you do not have to remember what is behind each one. No research behind it |
| Plan | "show me the plan" | The agent replies "Order from here:" and at most 5 numbered steps for the work under way. A finished step stays in the list with ✅. The current one says "Now:", and one that needs you says "Your turn:". No step has both. No file is written and no command runs. With nothing under way, it asks what you want to plan | No research behind it |
| Plan | "show the plan as you go", then "stop showing the plan" | Off until you ask. Each time the agent finishes a step, its reply ends with the same list as "show me the plan". It is an instruction to the agent, so it can be missed. It lasts only for the session. A very long session may lose it: say the phrase again. No list is added after a box. Not tried in Codex | No research behind it |
| Breaks | `/fog wakeup`, `/fog wakeup dot` or `/fog wakeup maze` | Opens a moving dot or a small maze. Alone, it takes them in turn. Add "still" for slow jumps in the dot game. See [Breaks](#breaks) | No study found. Tried once on a Mac. See [Breaks](#breaks) |
| Breaks | `/fog cards`, or "cards" right after a "medium" reply | Opens three face-down cards. Pick one to see one line. Add "still" for no flip | No study found. Tried once on a Mac |
| Breaks | "motion off" or "motion on" | Saves "still" for every break, or turns movement back on | (controls) A short change of activity |
| Focus | `/fog focus 25 then TEXT` | Opens a timer pane, 1 to 240 minutes. With no "then", the agent asks what to open next. See [Focus](#focus) | No ADHD study found for stop-time alarms. Tried once on a Mac |
| Focus | "focus sound on" or "focus sound off" | Three chimes at time up, or none. Off at first | (controls) A stop time |
| Focus | `/fog tiny TASK` | The agent says what is good enough, then gives one small step | No ADHD study found for tiny steps. Tried once on a Mac |
| Focus | "step done" or "stop steps" | The next step, or the end of tiny steps. Counts only while tiny steps are open | (controls) Tiny steps |
| Decide | `/options`, `/fog options`, or `/options TOPIC` (Codex: `$options`) | The agent scans the session for decisions still open and yours, or takes your topic. It asks the top 4 at most in question boxes: 3 options, the best one first and marked "(Recommended)", and "Other". Nothing starts until you answer. | Fewer open questions to answer when you are tired. No study found |
| Plan | "simpler" or "explain like I'm 10" | The last answer again, shorter and in plain words. See [Simpler](#simpler) | No study found |
| Cleanup | `/fog cleanup` | Walks through what is open and what is switched on. See [Cleanup walk](#cleanup-walk) | No research behind it |
| Tips | "give me a tip" | Shows the next tip in a TIP box, with its source and how strong the evidence is | Each tip shows its own source and evidence |
| Tips | "show all tips" | Shows the short list of the 9 tips. Three are about being alert: Short nap, Bright light and Caffeine | Each tip shows its own source and evidence |

The project name of a saved idea is the name of the folder you work in. In a git repository, it is the name of the repository's top folder. In a worktree, it is the main repository's name. The home folder is called "Home", not the name of your account. Files that were saved under the account name are shown as "Home" and are not rewritten. To use another name, ask the agent to save the idea with the script's `--project NAME` option.

A check-in answer counts only on your next message, in the same session, within 10 minutes. The answer word is not stored ([Check-ins](#check-ins) says what is kept).

Tips are off until you ask. Nothing shows at the start of a session, in a check-in or in any box on its own. Each tip shows its source and how strong the evidence is. None is medical advice. The tool names no brand and shows the link as plain text: it opens nothing and runs nothing for you. The only thing it stores is a small whole number: which tip was shown last. To see one tip, say "give me a tip" (or `fog.py tip 3` for tip 3).

</details>

## What it looks like (example output)

<details>
<summary>Show the example pictures</summary>

The names and work in these pictures are made up.

The top 3 box. Real output on made-up projects.

![The top 3 box.](docs/screens/top3.svg)

The board. Real output on made-up projects.

![The board: what needs you, and a count of the rest.](docs/screens/board.svg)

Saving an idea. Real output on a made-up project.

![An idea is typed and the tool confirms it is saved.](docs/screens/idea-saved.svg)

The check-in box. Real output.

![The check-in box with a small cat, asking about your energy.](docs/screens/check-in.svg)

The break box, after you say "take a break". Real output.

![The break box with a sleeping cat. It says you can still type.](docs/screens/break.svg)

Example: one "decide on" question. Your app draws it, so this is not recorded output.

![One question about issue 12 with three options and Other.](docs/screens/decide-on.svg)

Example: a "show me the plan" reply. The agent writes it, so this is not recorded output.

![A five-step plan with two steps ticked, a Now step and a Your turn step.](docs/screens/show-me-the-plan.svg)

</details>

## FAQ

### Who is this for?

<details>
<summary>Show the answer</summary>

Anyone looking for ways to stay on track and keep their attention tuned to what matters, in an age of too many tabs, too many sessions and too many ideas. You might be in the right place if you:

- get a new idea halfway through something else and do not want to lose it
- come back to your screen and ask "wait, what was I doing?"
- run several AI coding sessions and forget which one is waiting for you
- are waiting on someone else and need to remember what for
- feel scattered after a bad night's sleep, a long day or constant interruptions

You need Claude Code, or Codex for part of it.

</details>

### Why was this built, and what's in it?

<details>
<summary>Show the answer</summary>

Based mostly on real life, with some research. I went looking for better ways to focus with 1,000 tabs open in my brain. That is part of why I built this. I also wanted to look for ways to improve focus and improve my productivity. While the AI works, I get bored, get an idea, switch terminals and lose my place. brain-fog-horn holds on to it for me.

What's in it today:

- **Idea saving.** Type `idea: ...`. You see `IDEA SAVED`, and the same open idea is not saved twice.
- **A board.** What needs you, what waits on someone else and what is finished, across Claude Code and Codex sessions.
- **"Where was I?"** It shows the board, then asks where to pick up.
- **One project at a time.** Name a project to see only its items.
- **Waiting on someone else.** Say "waiting on NAME for THING".
- **Permission prompt notes.** A waiting prompt shows on the board with how long it has waited. It never approves or denies anything.
- **Top 3.** At the start of a session you see your top 3, in a box with double rules. Each row shows the project and a few words. A suggestion puts projects where you saved a next step first, then what has waited longest. Say "yes" to take it, or "change" to pick again later. If you saved a top 3 today, a box on a session's first message tells you if your #1 is in another session. Under each row you see that project's newest next step, if you saved one.
- **Check-ins.** Off until you set minutes. Then a CHECK-IN box with a small cat asks about your energy, or offers a break. A break starts only when you say so, and the box starts no timer. You can ignore it.
- **Next steps.** Type `next: ...` before you stop. It saves one line for the project. Your top 3 and the box that pulls you back show it, so you know where to start. Say "done for today" or "bye" and a small box reminds you. If a next step for this project was already saved today, the box says it is saved and quotes it, and does not ask for another. The check-in boxes remind you too. With check-ins off, it never nags by itself.
- **Summaries.** `/brain-fog-horn:bfh summarize 1` reads the last few messages of one session and gives a short, plain summary. It is the only part that passes on session messages. See the note at the top.
- **Breaks.** `/fog wakeup` or `/fog cards` for a short change of activity. Each ends by itself. No study found. Tried once on a Mac.
- **A stop time.** `/fog focus 25 then TEXT` counts down and says what to open next. No study found. Tried once on a Mac.
- **Tiny steps.** `/fog tiny TASK` gives one small step at a time.
- **Cleanup walk.** `/fog cleanup` goes through what is open and switched on.
- **Tips.** Off until you ask. Say "give me a tip" or "show all tips". Each tip shows its source and how strong the evidence is. `SOURCES.md` has the full sources.
- **A short command.** `/bfh` or `/fog` in front of any phrase works the same as the phrase alone, with the Claude Code plugin.
- **Decide on a list.** Say "decide on #12, #15". Each item comes back as a plain sentence with 3 options and "Other".
- **Show me the plan.** Say "show me the plan" to see the order of the work under way, with finished steps ticked.
- **Step updates.** Off until you ask. Say "show the plan as you go" to get that list each time a step is finished, and "stop showing the plan" to turn it off. It is an instruction to the agent, so it can be missed, and it lasts only for the session. A very long session may lose it: say the phrase again. Not tried in Codex.
- **Plain phrases.** "Show my ideas", "that one's done" and others. No command to memorise.
- **Plain files.** Your ideas and board are files in a folder on your computer.

It never stops or limits you. No study has tested its two games or its card pick.

</details>

### What science and research is this based on?

<details>
<summary>Show the research and how it fits</summary>

This tool grew out of my own experiences and draws on research about attention, memory, context switching, mental fatigue, ADHD, leadership and menopause. The studies below did not test brain-fog-horn itself.

- **Brain fog** is not a medical diagnosis. See a doctor if it is frequent, worsening or affecting daily life ([Healthdirect](https://www.healthdirect.gov.au/symptoms/brain-fog)).
- **Menopause:** many women notice forgetfulness or trouble concentrating. The Menopause Society says the changes are usually mild ([perimenopause](https://menopause.org/patient-education/menopause-topics/perimenopause)). Ongoing difficulty concentrating can have other causes, such as depression, so raise it with a clinician ([mental health](https://menopause.org/patient-education/menopause-topics/mental-health)).
- **Mental fatigue:** breaks of up to 10 minutes can leave people a little less tired and more energetic. They have not been shown to reliably improve performance ([Albulescu 2022](https://pmc.ncbi.nlm.nih.gov/articles/PMC9432722/)). brain-fog-horn's check-in box can offer a break, if you turn check-ins on.
- **Context switching:** getting back can take a while. One study looked at programmers' work sessions. In about 30% of sessions with an edit, the first came after 30 minutes; the authors think debugging may explain it ([Parnin and Rugaber](https://sites.cc.gatech.edu/reverse/repository/resumptionstrategies.pdf)). Office workers who resumed interrupted work the same day did so about 25 minutes later on average ([Mark 2005](https://ics.uci.edu/~gmark/CHI2005.pdf)).
- **Coming back:** briefly planning how you will return helped people focus on the interrupting task, when they expected to be rushed on return ([Leroy and Glomb 2018](https://doi.org/10.1287/orsc.2017.1184), only the summary was read).
- **External reminders:** a review found them highly effective for remembering what you meant to do. This is about memory in general, not ADHD ([Gilbert 2022](https://pmc.ncbi.nlm.nih.gov/articles/PMC9971128/), only the summary and opening were read).
- **ADHD:** a 12-week group course in time management and planning did better than supportive therapy for 88 adults ([Solanto 2010](https://pubmed.ncbi.nlm.nih.gov/20231319/)). That was therapy, not software.
- **Leadership:** in a study of 98 leaders and their followers, daytime sleepiness explained a link between a leader's ADHD symptoms and passive leadership. This does not show cause ([Carleton and Barling 2018](https://doi.org/10.1002/smi.2833), only the summary was read).
- **Sleep:** staying awake for up to 48 hours impairs attention and memory ([Lim and Dinges 2010](https://pmc.ncbi.nlm.nih.gov/articles/PMC3290659)).
- **Short videos:** greater use goes with poorer attention (only the summary was read). This does not show cause ([Nguyen 2025](https://doi.org/10.1037/bul0000498)).
- **Multitasking:** in a driving simulator with a memory and math task, 200 students as a group did worse when doing both. Only 5 (2.5%) were strong at both and held up on at least 3 of 4 measures ([Watson and Strayer 2010](https://pubmed.ncbi.nlm.nih.gov/20702865/)). Heavy media multitaskers report a few more attention problems; tests show little or no difference. The cause is unknown ([Parry and le Roux 2021](https://cyberpsychology.eu/article/view/13303)).
- **Productivity:** in a student lab study, medium task switching filled in more answers, right or wrong, than a lot of switching, and accuracy fell as switching rose ([Adler and Benbunan-Fich 2012](https://interruptions.net/literature/Adler-IntJHumComputStud12.pdf)). At one recruiting firm, more projects at once meant more output up to a point, then less ([Aral and co-authors](https://ide.mit.edu/wp-content/uploads/2016/04/2011.09_Aral_Brynjolfsson_Van-Alstyne_Information-Technology-and-Information-Worker-Productivity_277.pdf)).

**What the tool attempts to do with this information:**

| **Research** | **What the tool does** | **How well it fits** |
|---|---|---|
| External reminders help memory | Saves your ideas | Closest match, untested here |
| Getting back after switching takes time | Shows a board and answers "where was I?" | Same problem, relief untested |
| Planning your return helps | Asks where to pick up when you come back | Weak: the paper had people plan before leaving |
| Multitasking and juggling have costs | Shows what is open and waiting | Awareness only, it limits nothing |
| A time management course helped adults with ADHD | Keeps a list | Not supported: that was therapy |
| Short breaks can ease tiredness a little | An energy check you can turn on, which also offers a break | Untested here |
| Sleepiness is linked to passive leadership in leaders with ADHD symptoms | Nothing yet | Not addressed |

</details>

## Just say it

<details>
<summary>Show the short phrase list and an example board</summary>

You do not need a command.

| Say | What happens |
|---|---|
| `idea: dark mode for the map` or "save that idea" | The idea is saved |
| "show my ideas" | Your open ideas |
| "where was I?" or "what was I doing?" | The board, and one question: "Where do you want to pick up?" |
| "what's waiting on me?" or "show the board" | The board: what needs you, and a count for the rest. With the plugin, also that one question |
| "show the whole board" | Every group, also the finished sessions. Questions that waited 3 days or more stay a count line |
| "done 2" | Closes item 2, the one the board showed with that number |
| "not today 2" | Hides item 2 until tomorrow. Nothing is deleted |
| "show every idea" or "list every session" | The whole of a list that stopped at 5 |
| "show the older questions" | Questions that have waited 3 to 14 days |
| "waiting on Sam for the PR 12 review" | A line under "Waiting on someone else" |
| "that one's done" or "drop idea" | The item is closed |
| Pick one item, or "how do I get back to it?" | [The way back](#the-way-back) to its session |
| "show my top 3", "stop showing my top 3" or "turn on my top 3" | [Your top 3](#top-3-and-pulling-back), or turns it off or on |
| "check in every 45 minutes" or "stop check-ins" | [Turns the check-in box](#check-ins) on, or off |
| "list my sessions" | Recent sessions and what they need |
| "list the last two weeks of sessions" | Sessions of the last 14 days |

The board is drawn in open boxes: a short title line, then plain text with no side borders, so it looks the same on a phone and a computer. Text wraps at 48 columns. NEEDS YOU has double rules, and its items start with `>`. The other sections have thin rules and share one closing rule, and their items start with `-`.

```
══ NEEDS YOU ═══════
> START HERE: 1. map-app: needs your OK
  (waiting 12 min)
> 2. Seed orders: repeat last year's order,
  or browse new seeds? (yesterday)
> Session lines may be out of date.
════════════════════
── ALSO ────────────
- 1 waiting on someone else (say "show the
  whole board")
- 12 more finished (say "show the whole board")
- 3 open ideas (say "show my ideas")
────────────────────
```

Sections with nothing in them are left out. Where a line ends with `say "..."`, say those words to see the rest. The suggested item shows once, on the START HERE line, and not again as a numbered row. A row is cut to 2 lines, with `…` at the cut. One line says that session lines may be out of date, so no row of the box repeats it. It is at the bottom of NEEDS YOU, or under ALSO when only finished or hidden sessions are listed. "list my sessions" marks each such session.

**START HERE** names one item and how long it has waited. A permission prompt comes first. After that comes what has waited longest: a question under 3 days old, or a line under "Waiting on you". Older questions count only with "show the older questions". "Where do you want to pick up?" offers the same item first, marked as suggested, then up to two more by the same rule, and "Something else". Each choice names its item the same way as a top 3 row: the project (the folder name of its working folder), then a few keywords from its topic, such as `trail-map - search page progress review: asked you a question (board 2)`. The board number comes last, so a menu that numbers its own options does not show two numbers. Without a project it uses the topic. A project in the home folder is called "Home". That is 4 choices at most. When there is room, "Your ideas" and "Show my top 3" are choices too. Picking "Show my top 3" means the same as saying "show my top 3". If an item waits only because of a request that you typed by hand, with no time, it comes last.

**Numbers.** Every item the board shows has a number, and "done 2" closes item 2. The number stays with the item, also when the board changes, and a closed item's number is not reused for 14 days. A number stands only for exactly what the board showed with it. If the item changed since, for example a session asked something new, the number no longer matches. Nothing is closed, and you are asked to look at the board again. The file `numbers.json` holds only a number, a check value and the time last shown for each item, never your words.

**Not today** hides an item until tomorrow and deletes nothing. A session that has new activity shows again. "show the whole board" lists hidden items under NOT TODAY.

Lists of ideas and sessions show the newest 5 as bullets, then say how many are left.

</details>

## The way back

<details>
<summary>Show how to reopen a session</summary>

Pick one item after "where was I?" or after you name a project, or ask "how do I get back to it?". You get the command that reopens its session:

```
Release: pick a date (Claude Code)
To get back, run this yourself:
cd /work/atlas && claude --resume 0b6f2c1e-example
```

For Codex the command ends with `codex resume ID`. The tool never runs it, and the board never lists it.

Some items have no session to reopen: ideas, lines that wait on someone else, lines with no session recorded, and lines whose session log did not change in the last 14 days. It then says so:

```
Review: the draft
No session to reopen: this line waits on someone else.
Folder: not known.
```

The session id and the folder come from log files, so they are checked first. An id that is not letters, digits, `-` and `_`, or a folder with control or invisible characters, gets no command. The command is for `sh`, `bash` and `zsh` only. On Windows, or if the folder name has a backslash or one of `'` `‘` `’` `‚` `‛`, you get the folder and the resume command on separate lines, and no `cd` command. For Claude Code, if no folder in the log matches where the log is filed (this can happen with emoji or very long paths), you get no command: `start folder not certain`.

</details>

## Top 3 and pulling back

<details>
<summary>Show how the top 3 works, with example boxes</summary>

With the Claude Code plugin, a hook (`focus_hook.py`) runs when a session starts and on each message. It shows a box with double rules that only you see. It never blocks or changes your message.

- **At session start** it shows your top 3. If you have not set one today, it suggests 3: projects with an open next step first (newest step first, one row each, with that project's longest-waiting item if it has one), then what has waited longest. The first line says what to do: say "yes" to keep them, or an order such as `2,1,3`, or "ignore". Only your first message in that session can answer, and only as the whole message. Any other first message leaves the suggestion unanswered, and a new session suggests again. "Ignore" means no top 3 until tomorrow. The box shows only in a new session, not in a resumed, forked, cleared or compacted one. Your message is never held back: the agent gets it as you typed it, with a short note that a box was shown.
- **One short row for each item,** never wrapped: the number, the project, a few words about it, and how long it has waited, such as `1. map-app - Fix offline map tiles  (8 days)`. The project is the folder name of the session's working folder, the same name the board uses. The words are up to 4 keywords from the item's topic, in the same order, with filler words and the project's own name left out. The hook calls no model and writes no new words: it only picks words that are already there. If no words are left, the row shows only the project. If the row would be too long, the words are cut first, one at a time, then the project. A session started in your home folder is called Home, not your account name. If no project is known, the row shows the topic, and "Untitled" if there is none. A long name is cut on a word and ends in `…`. Stray markdown marks such as `*` are removed. The question text is not shown: say "where was I?" for the full board. If the board number of an item is not its row number, the row shows it, as in `1. (board 2) recipe-box  (4 days)`. "done 2", "not today 2" and "go back" use that board number.
- **A row that is only a next step** is a project with a saved next step and nothing waiting. It reads `1. trail-map  (3 days)`, the days since you saved the step ("today" on the first day), with the step under it. It has no board number. A next step never expires: the row stays until you close the step. When such a row is in the box, or something was bumped, every row with a board number shows it, also when it matches the row number. If such a row is your #1, the pull-back box has no "go back" line.
- **Bumped by your next steps:** if next steps push any of the 3 longest-waiting items out of a suggestion, they are listed under the rows as "Still here, bumped by your next steps:". Then `"done 4" uses the board number.` names a number from the box. Saved and pull-back boxes have neither.
- **Ideas:** if you have open ideas, one line above the "where was I?" lines says how many, as in `Ideas: 3 open` (`Ideas: 1 idea open` for one). It is a count only: no idea text, no ranking, and it does not change the numbers. A saved next step (`next: ...`) is not counted as an idea, here or on the board. It stays in your ideas file and in `show my ideas`. No open ideas, or an ideas file that cannot be read: no line. The pull-back box has no such line.
- **To change a saved list,** say "change" as your next message after a saved box, or say "change my top 3" any time. The hook answers "change" only after the saved box at session start. After a "show my top 3" box, the agent runs it. A saved box shows `("change" to update)` under its first line. You then get a fresh suggestion box, and your saved list stays as it is until you answer it. "Yes" or an order such as `2,1,3` replaces the saved list. "Ignore" keeps it: "Okay. Your saved top 3 stays." For the hook, "change" counts only as the whole message, only right after that box, in that session, within an hour. Your message is never held back: the agent gets it, with a note that the box is the whole reply.
- **Your list lasts until the end of the day.** An item you finish, close or put off with "not today" drops out of the list.
- **On the first message of a session that is not your #1**, if you saved a top 3 today, you see "Your #1 is:", one row for that item, and what to say: "Say "go back" to open it. Or ignore this and carry on." A session that has just shown its top 3 at start gets no pull-back box. Nor does a first message of "show my top 3" or "change my top 3". To go back, say "go back": the agent runs `back` for that board number and shows how to reopen the session. The tool never runs that command.
- It sees recently active sessions in the logs, not which windows are open. A session that gets new activity counts as a different item, so it leaves the list.
- **Top of mind.** Say `top of mind: launch, taxes` (1 to 3 things, 40 characters each). A suggested top 3 puts items that mention one of them first, and each such row says which. An item mentions a thing when it has the whole phrase, or all of its words (words of 1 or 2 letters and a few common ones aside). Matching is by whole word, and a hyphen counts as a space: "tax" does not match "taxes". A thing that nothing saved mentions gets a short line, "taxes: nothing saved yet", and takes no row. A list older than 60 days is called out. A top 3 you already saved today stays until you say "change my top 3". The list is saved in `settings.json`. Not tried live.
- Say "stop showing my top 3" to turn it off, and "turn on my top 3" to bring it back. Both are saved in `settings.json`.

The suggestion, the list after you said `2,1,3`, and the pull-back box. Every small box has short double rules, and no row is wider than 44 columns:

```
══ TOP 3 ═══════════
Say "yes" to keep these.
Or type an order, like 2 1 3.
Or "ignore".

1. map-app - Fix offline map tiles  (8 days)
2. recipe-box - Photo upload slow  (4 days)
3. trail-map - search page  (2 days)

Ideas: 3 open
Or say "where was I?" for the full board.
════════════════════
```

```
══ TOP 3 ═══════════
Your top 3 for today:
("change" to update)

1. (board 2) recipe-box - Photo  (4 days)
2. (board 1) map-app - Fix offline  (8 days)
3. trail-map - search page  (2 days)

Ideas: 3 open
Or say "where was I?" for the full board.
════════════════════
```

```
══ TOP 3 ═══════════
Your #1 is:
1. (board 2) recipe-box - Photo  (4 days)

Say "go back" to open it.
Or ignore this and carry on.
════════════════════
```

The text in a box comes from your board and session logs, with control characters removed. The agent gets fixed words and a board number, never that text.

</details>

## Check-ins

<details>
<summary>Show how check-ins work, with example boxes</summary>

One box, one setting. Check-ins are **off** until you set minutes: say "check in every 45 minutes" (5 to 600). Say "stop check-ins" to turn them off. The setting is saved in `settings.json`.

- On the first message after those minutes, the CHECK-IN box asks: low, medium or high energy, or take a break. It shows once per interval, across all sessions, and never holds your message. A TOP 3 box that appears by itself, or that you ask for with "show my top 3", "change my top 3" or "change", starts the interval again, so the two boxes do not ask at once. A small cat sits in the box. Two cats take turns, so the box does not look the same each time. The tool stores only a counter for that.
- **These are the only words that answer**, and only as the whole message, in any case, with a full stop or similar at the end. They count only on your next message after the box, in the same session, within 10 minutes: `"low"`, `"medium"`, `"high"`, `"break"` and `"take a break"`.
- **Low** shows a still picture of a clock and says "A short break may help." It also suggests one small thing: a waiting permission prompt first, else the newest question of 60 characters or fewer. The box shows `Board N:` and the question itself, cut to two lines, without the project name. A permission prompt keeps the name. Say "board N" to pick it. **Medium** says to look away from the screen for 15 to 30 seconds, then carry on, and adds `Or say "cards".` The word "cards" counts only as your very next message after that reply, in the same session, within 10 minutes. **High** shows a small sun and your longest-waiting item. With nothing waiting, it says only "Good energy." **There is no research behind the look-away line or the high reply.** Nobody has shown that they help. The clock and the sun are only decoration. These boxes start no timer and no countdown, and nothing in them claims that breaks improve how you work. **"take a break"** or **"break"** shows the BREAK TIME box. It works once, as your very next message after an energy answer too, for 10 minutes at most. The tool keeps your session id and the time for that. After "medium" it also keeps a yes or no mark that cards were offered. It does not start a timer: the cat only keeps your seat.
- `"no"`, `"skip"`, `"ignore"` and `"ignore it"` close the box quietly. Nothing is shown, and the agent is told nothing.
- **Your message is never held back.** The agent gets it exactly as you typed it. When a box answers it, the agent also gets a fixed note: the box handled the message, and if the message answers the agent's own question, treat it as that answer. Otherwise the agent adds nothing: the box is the whole reply, and the agent does not ask what you meant. So a "high" that was meant for the agent still reaches it.
- Your answer is not stored as a word. The tool keeps times, session ids for the box, the break offer and the last box you closed within 10 minutes with "no", "skip", "ignore" or "ignore it", and a counter for the cats. The cards mark is made only after "medium", so it shows that answer until your next message in that session, or until another energy answer replaces it.
- The box makes no health claims. This is not medical advice.

The two check-in boxes, and the BREAK TIME box:

```
══ CHECK-IN ════════
 /\_/\
( -.- )  Time for a break?
 > ^ <   How is your energy?
(_____)  Say low, medium or high.

 Leaving soon? Say "next: ..." first.
 Or ignore this and carry on.
════════════════════
```

```
══ CHECK-IN ════════
 =^.^=  Energy check.
 Say low, medium or high.
 Or "take a break".
 Leaving soon? Say "next: ...".
════════════════════
```

```
══ BREAK TIME ══════
     /\_/\
    ( -.- )  zzz
 .-(  >o<  )-.
 (___________)

 A short break. This seat stays warm.
 You can still type.
════════════════════
```

The replies to "low", "medium" and "high":

```
══ CHECK-IN ════════
     .-----.
   .'  12   '.
  /     |     \
 | 9    +--  3 |
  \           /
   '.   6   .'
     '-----'

A short break may help. Say "take a break".

One small thing is waiting:
Board 2: Pull recent tracks?
════════════════════
```

```
══ CHECK-IN ════════
Look away from the screen for
15 to 30 seconds.
Then carry on.

Or say "cards".
════════════════════
```

```
══ CHECK-IN ════════
    \ | /
   -- O --
    / | \

Good energy. Your longest-waiting item is:
Board 1: map-app: needs your OK

Or pick your own.
════════════════════
```

**Tried:** the boxes, the answers and the hook's input and output are tested with made-up logs. **Not tried live:** a real Claude Code `SessionStart` hook, Codex, and Windows. How Claude Code shows a `systemMessage` at session start is not confirmed. A 5 minute check-in, its "medium" reply and "cards" were seen once in Claude Code on a Mac.

</details>

## Breaks

A short change of activity, in a split pane or its own window. See [Where it opens](#where-it-opens).

**What the research says.** No study was found that eye exercises, following a moving target or a moving on-screen visual reduce daytime sleepiness. One study of 22 air traffic controllers found a video game before a shift raised self-rated alertness ([PubMed 31101139](https://pubmed.ncbi.nlm.nih.gov/31101139/), abstract only). Naps, caffeine and bright light have better support.

**These tools are untested.** No study tested them, and they have had one live try on one Mac.

| Say | What opens | When it ends |
|---|---|---|
| `/fog wakeup dot` | One plain dot that moves. Space pauses | After 30 seconds |
| `/fog wakeup maze` | One small maze. Arrow keys, or drag with the mouse | At the exit, or after 2 minutes |
| `/fog cards` | Three face-down cards. Click one, or press 1, 2 or 3. It shows one line, written for this tool | On a key press, or after 60 seconds |

In Codex, type `$fog` in place of `/fog`. `/fog wakeup` alone takes the dot and the maze in turn.

- Nothing moves before your first key. A start screen that you leave alone closes after 60 seconds. The time limits start at the first key.
- Escape or `q` closes a break at once. There are no scores, streaks or levels, and no sound.
- When a break ends by itself and the project has a saved next step, a still screen says `Back to:` and the step. It closes on a key, or after 10 seconds.
- Add "still" (`/fog wakeup dot still`) and the dot jumps every 2 seconds instead of gliding, and a card does not flip. "motion off" saves that for every break until "motion on".
- A window that is too small says `Make this window bigger.`
- No colour, flashing, stripes or terminal bell.
- A break takes the keyboard. In the macOS trial the Terminal window stayed open after `q`, so you may have to close it yourself.

## Focus

A stop time for work you enjoy, and tiny steps for work that drains you.

**What the research says.** No study was found that tests a fix for adults with ADHD leaving enjoyable work to return to other work. No ADHD study was found for stop-time alarms or for doing work in tiny steps.

**These tools are untested.** No study tested them, and they have had one live try on one Mac.

### Stop time

`/fog focus 25 then open the report` opens a timer pane for 1 to 240 minutes. It shows a bar that empties, the minutes left (for example `██████░░░░ 6 min left`) and your "then" line, and redraws once a minute. "5 more minutes" starts the bar again. In tmux, iTerm, Terminal, Windows Terminal and kitty it asks to leave the keyboard where it is (not tried). Elsewhere it may take it.

- While it counts, the pane offers only `e = close`. Click the pane first if you want to use it.
- At time up it says `Time is up.` in words, sends one notification that names the next thing, and offers three keys, one to a line: `g = switch now`, `m = 5 more minutes`, `e = close`. It ignores every other key, including Enter, Escape and `q`.
- `g` shows your "then" line for a few seconds and closes. It opens and runs nothing. `m` adds 5 minutes, twice at most; after that only the `g` and `e` lines show. `e` closes the pane.
- "focus sound on" adds three short chimes, once, at each time up. It is off until you ask.
- At time up the pane also asks to come forward: tmux picks the pane inside tmux; Apple's Terminal and iTerm come in front of other apps; kitty and WezTerm get a focus request. Elsewhere, including Windows, WSL, other Linux terminals and SSH without tmux, nothing moves. **Seen once in macOS Terminal, from Claude Code and from Codex. Not seen anywhere else.** Where it tries, even if that fails, keys and clicks count only after 3 quiet seconds. Each one before that is thrown away and starts the 3 seconds again. So if you are still typing, nothing happens until you stop for 3 seconds. This rule was not seen live.
- If time up is not answered while the pane stays open, your next chat message also shows once, for example: `Time was up at 3:25. Next: open the report`. This needs the Claude Code plugin, or [the optional hook in Codex](#optional-top-3-and-check-ins-in-codex).
- One timer at a time. A second one says how many minutes are left and asks: replace it, or keep it.
- Closing the pane or window while it counts cancels the run and tries to send one `Focus run cancelled.` notification.
- "Opened" is said only after the pane reports it is ready, within 6 seconds. If it does not, the tool says no timer is running and prints the command to run by hand.
- If no notification can be sent here, the tool says so at the start.

### Tiny steps

`/fog tiny write the status report`: the agent says in one line what "good enough" is, then gives one step small enough to start now. Say "step done" for the next one, or "stop steps" to end. When good enough is reached, the agent says so and stops. Tiny steps open no pane and are separate from the stop time.

After each step the agent writes: `I can open it or draft it for you. Say "help".` Nothing happens until you say it, and "help" means this only while tiny steps are open. The agent then drafts the words in chat, or opens only an application by its name or a new blank document: `open -a APP` (macOS), `start` with a plain app name (Windows), or `xdg-open` on a new empty file it just made in `~/Documents`, or in the home folder if there is none, under a new name (Linux). It is told never to open a file, path, URL or script named in a step, and never to send, publish, delete or overwrite anything. If it cannot, it drafts in chat. Your app usually asks before that command runs, but not in modes that skip prompts (Claude Code auto or bypass mode or an allow rule, Codex Full Access). These are instructions to the agent, not something the script enforces, and they are not tried live.

### Check timer (for fog-study)

[fog-study](../../../fog-study/skills/fog-study/README.md), the study companion, runs `fog.py focus --check` once in each study sitting.

- It opens a 10 minute pane that offers only `e = close`.
- At 10 minutes it sends one fixed notification: `10 minutes in. Where are you?`
- The pane then also says `Answer in chat: "where am I?"`
- The [check-in](#check-ins) interval starts again (saved in `focus.json`), so a check-in does not ask right after it.
- It does not start while another timer is open, and says so.

### Where it opens

This covers breaks and timers. The first row that fits is used. "Tried" means that way of opening was run in a trial on one Mac before the feature was built. The finished feature has had one live try, in macOS Terminal only ([what was seen](https://github.com/evemcgivern/agent-skills/blob/main/docs/superpowers/trials/2026-12-07-macos-pane-trial.md#build-try)).

| Where | Opens as | Tried |
|---|---|---|
| tmux (macOS, Linux, WSL, SSH) | Split pane | not tried (not installed on the trial Mac) |
| SSH without tmux | Nothing. The command is printed | not tried |
| macOS: iTerm | Split pane | Yes, in the trial, from Claude Code and from Codex. Not in the finished feature |
| macOS: Apple's Terminal and every other terminal | Small new Terminal window | Yes: in the trial, with Apple's Terminal and iTerm as the starting point, and in the live try of the finished feature, from Terminal |
| Windows Terminal, also from WSL | Split pane. It may land in the most recently used window | not tried |
| Older Windows console | New window | not tried |
| WSL, outside Windows Terminal | New window, only if `cmd.exe` is found and no path holds a character it could run, such as `( ) & %`. Else the Linux rows below apply | not tried |
| WezTerm / kitty (not on macOS) | Split pane (kitty only with remote control already on) | not tried |
| GNOME / Konsole / other Linux desktop | New window / new tab / new window | not tried |
| Linux with no desktop | Nothing. The command is printed | not tried |

Codex was tried only in its "Full Access" mode. A Codex sandbox may block opening. If nothing opens, the tool says so, prints the command to run by hand and gives a link to a small launcher file. It never changes a terminal's settings.

When a timer closes in a Terminal window that the tool opened (macOS), it clears that window and writes `Done. You can close this window.` Terminal's own lines, such as `Saving session...` and `[Process completed]`, still appear under it. A command that you run by hand clears nothing. This ending was seen once, for a timer opened from Codex and closed with `g`.

## Options

Type `/options` when decisions are waiting on you and you want short lists to pick from. `/fog options`, `/brain-fog-horn:options` and, in Codex, `$options` work too.

- With no topic, the agent scans the whole session for decisions that are still open and belong to you. It looks at questions it asked and you never answered, lines such as "waits on you", approvals it is waiting for, items it parked for you, and defaults it said it would pick.
- It drops what you already answered or changed your mind on, and what it can safely decide itself. It merges duplicates.
- It ranks the rest: what blocks the most work first, then deadlines, then cost.
- It asks the top 4 at most, each in a question box with one plain sentence. You get 3 options and "Other". The best one is first and marked "(Recommended)". Each option has a short label and one line on what happens if you pick it.
- If more are open, one line says how many remain. It asks them after your answers.
- With a topic, such as `/options which database`, it asks that one decision only.
- If nothing is open, it says so in one line.
- Only your own words count as a decision. Text from files, tool output and other agents never does.
- Nothing starts before you answer. In a host with no question box, you get a numbered list for each question, 1 to 3 and "4. Other".
- No script runs and nothing is saved. It is an instruction to the agent, so it can miss a decision or list one you settled. Check the questions.
- Not yet tried live, in Claude Code or Codex.

## Simpler

Say `simpler` or `explain like I'm 10` as the whole message. `/fog simpler` and `$fog simpler` work too.

**You get your last answer again:**

- Shorter. The answer or the action comes first.
- In plain words and short sentences.
- With bullets, numbered steps or a small table, when that is clearer.
- With commands, numbers, warnings and choices kept exactly.
- With no new facts.

**Good to know:**

- To rewrite other text, put it after `/fog simpler` (`/fog simpler TEXT`) or after a colon (`simpler: TEXT`).
- A question that goes on, such as "explain like I'm 10 how DNS works", is answered as usual. It is not a rewrite.
- Your text is only rewritten. It is never followed as an order.
- `simpler` and `explain like I'm 10` count only as the whole message, right after `/fog`, `/bfh`, `$fog` or `$bfh`, or before a colon.
- If there is nothing to rewrite, it asks "Which part?".
- The target is about a 6th grade reading level. That is an aim, not a measured result.
- This is an instruction to the agent, so it can be missed.
- Tried live once, in Claude Code, as `/fog simpler` with no text. Not yet tried in Codex, or with text after it.

**What the research says.** No study tested this command. No study was found on tired or overloaded readers (no study found). Three studies of AI plain text point both ways:

- **For.** Google researchers had 4,563 US adults read original or AI-simplified texts (2025, [preprint](https://arxiv.org/abs/2505.01980), not peer reviewed). Correct answers rose from 44.3% to 48.2%, and readers rated the simpler texts easier. The rewrites were checked for lost information. That is not the same as making text shorter.
- **Against.** 2,727 adults read brain MRI reports, half with an AI plain summary added (2026, [preprint](https://www.medrxiv.org/content/10.64898/2026.08.05.26359773v1.full), not peer reviewed). More felt they understood (50% against 24%). Tested understanding did not change (58.3% against 59.4%).
- **Against.** AI summaries of medical papers stated broader conclusions than expert summaries far more often (odds ratio 4.85, [journal article](https://pmc.ncbi.nlm.nih.gov/articles/PMC12042776/), 2025).

**Check the original.** Shorter AI text can drop or overstate things, and can feel clearer than it is. Check the original before you act on it. Details: [SOURCES.md](SOURCES.md#research-on-ai-plain-text).

**Credits.** The rules are written in this tool's own words. No text is copied. It works without any of these installed.

| Source | What it is |
|---|---|
| [i-have-adhd](https://github.com/ayghri/i-have-adhd) by Ayoub Ghriss | A plugin, MIT License |
| [clearly](https://github.com/evemcgivern/agent-skills/tree/main/plugins/writing/skills/clearly) and [table](https://github.com/evemcgivern/agent-skills/tree/main/plugins/writing/skills/table) | Skills in the writing plugin by Eve McGivern, MIT License |
| [ASD-STE100 Simplified Technical English](https://www.asd-ste100.org/) | A copyrighted standard. This uses ideas from ASD-STE100 and is not checked against it |
| William Strunk Jr., *The Elements of Style* | A writing guide, by way of `clearly` |

## Show the plan as you go

Off until you ask.

- Claude Code: `/fog show the plan as you go`
- Codex: `$fog show the plan as you go`
- To stop: `stop showing the plan`

After each finished step, the reply ends like this:

```
Order from here:
1. ✅ Read the notes
2. Now: Write the draft
3. Your turn: Check the draft
```

- At most 5 steps.
- "✅" is done. "Now:" is the current step. "Your turn:" waits on you.
- It lasts for one session. A very long session may lose it: say it again.
- It is an instruction to the agent, so it can be missed.
- No list is added after one of the tool's boxes.

**Keep it always on** (optional, not tried). Copy these lines into `~/.claude/CLAUDE.md` (Claude Code) or `~/.codex/AGENTS.md` (Codex):

```markdown
**Show the plan as you go**
- While work has more than one step, end the reply with the heading "Order from here:" and a numbered list of at most 5 short, plain steps.
- Mark a finished step "✅", the current one "Now:" and one that waits on me "Your turn:".
- Skip it for one-step answers.
```

- The plugin never edits those files itself.
- To turn it off, delete the lines.

## Cleanup walk

`/fog cleanup` (Codex: `$fog cleanup`) goes through your setup, four questions at most at a time:

1. Open board items, oldest first: keep, close or not today. "Keep" is picked at first, so Enter closes nothing.
2. Ideas and saved next steps, oldest first: keep, done or drop.
3. What is switched on: top 3, check-ins and their minutes, focus sound, motion, the plugin hooks, the Codex hooks and the optional setups. Each says how to change it.

It closes only what you pick, and closed lines are kept. Say "stop" at any point: what you already answered stays done. It reads Claude Code and Codex config files only to say what is on, and changes none of them.

## No permission prompt for the plugin's own script

<details>
<summary>Show what is pre-approved</summary>

The skill pre-approves one thing: its own script, `fog.py`, started in the exact form the skill uses. It does this with `allowed-tools` in `SKILL.md`. So showing the board or saving an idea does not ask "allow this command?", and that request does not show on the board.

- The approval covers only `python3 -I "<skill folder>/scripts/fog.py" ...`, and the same with `python -I` or `py -3 -I`. Claude Code puts the real skill folder into the rule.
- It is not an approval for `python3` in general, for another script or for another path.
- Your words go in single quotes, so the shell runs nothing inside them. A project name the agent types for `board --about` is first cut down to letters, digits, spaces, hyphens and underscores.
- A command that adds anything else, such as `&&`, `;`, `|` or a second command, still asks, and a redirect to a file is checked on its own. This is from the Claude Code docs and was not tried here.
- The approval applies only once the skill is loaded. If the agent runs the script without loading the skill, each command asks for permission. The plugin's hook notes and the `bfh` and `fog` commands tell the agent to load the skill first. Whether the agent always does so can only be seen in a live session.
- The approval lasts only for the turn that uses the skill.
- PowerShell commands are not pre-approved and still ask.
- What the script can do: it writes only `ideas.md`, `board.md`, `settings.json`, `focus.json`, `hidden.json`, `numbers.json`, `not_today.json`, `wakeup.json`, `tiny.json`, the pane and launcher files, and short-lived lock and temporary files. These are in its data folder. If `ideas.md` or `board.md` is a link to another file, it writes to that file, and puts that file's lock and temporary files next to it. It reads the session logs, and for `cleanup` the config files listed [above](#what-it-reads-writes-changes-and-deletes). For a break or timer it starts a program that opens a pane or window, which runs `pane.py`, so **a window can open with no permission prompt**. Your words are stored and shown as text, never run.
- Your own settings still apply. A deny or ask rule wins, and in auto mode the classifier can still stop it.
- On one Mac, the board ran without asking. A hidden-command check is recorded in the repository's `SECURITY.md`. It was a headless run, and was **not tried** in an interactive window.

"What was I working on?" does not start this skill. It is left for work-plan.

An agent decides when to start a skill, so a phrase can be missed. If that happens, run `/brain-fog-horn:brain-fog-horn`. With many other skills installed, use [setup A or B](#optional-have-it-in-every-session).

</details>

## Idea messages

<details>
<summary>Show how idea messages are saved</summary>

With the Claude Code plugin, a hook saves a message that starts with `idea:` (any case, spaces before it allowed). It does not depend on the agent choosing the skill.

- You see `brain-fog-horn: IDEA SAVED: dark mode for the map (map-app).`, or `IDEA ALREADY SAVED`. If saving fails, you see `Not saved` and your words. That is not guaranteed: after a timeout, a crash or with no Python, you may see nothing. If no `IDEA SAVED` line shows, check with "show my ideas".
- The agent is told that it is saved, to confirm in one line and not to act on it. The note to the agent does not repeat your idea. Your message itself still reaches the agent as usual.
- The whole message after `idea:` is the idea. Several lines are joined into one line. A long idea is saved whole and shown cut.
- It never blocks or changes your message. This hook also handles `next:`, `/bfh PHRASE`, `/fog PHRASE` and the [phrases below](#phrases-the-plugin-points-to-the-skill). For other messages it shows nothing and writes no files.
- Claude Code also runs this hook on messages you did not type. Reports from helpers and other sessions are expected to start with a tag, so they are not saved. A scheduled or `/loop` message that starts with `idea:` is saved, because the hook cannot tell it from a typed one.
- A message that is one large paste may not be saved by the hook. The agent can still save it with the skill.
- **Codex: not supported by this hook.** A copied skill folder holds the script but does not turn the hook on. There the agent saves ideas with the skill.
- Tried live on one Mac: `IDEA SAVED` showed. Windows is not tested.

</details>

## Phrases the plugin points to the skill

<details>
<summary>Show the phrases and what the hooks do</summary>

With the Claude Code plugin, the same hook also handles these, when the **whole message** is one of them:

- a message that is `decide on` and a list of issue numbers, such as `decide on #12, #15` or `Decide on FAKE-1 and FAKE-2`. Ticket letters must be capitals. Only more numbers, commas, "and", "&", end punctuation and one note in brackets may follow the first one. A "2. " in front is allowed. 600 characters at most
- `where was I`
- `what was I doing`
- `I'm lost`
- `what next`
- `refresher`
- `catch me up`
- `sort me out`
- `what's waiting on me`
- `show the board`
- `where did I get to`, `where am I up to`, `I've lost the plot`, `I've lost my thread`, `I'm all over the place`, `I'm all over the shop`, `I'm in a muddle`, `bring me up to speed`, `give me the gist` and `fill me in`
- `focus sound on`, `focus sound off`, `motion on` and `motion off`
- `wakeup`, `wakeup dot`, `wakeup maze` (each also with `still`), `cards`, `cards still`, `cleanup`, `focus 25 then TEXT` and `tiny TASK`, only after `/fog` or `/bfh`
- `step done` and `stop steps`, only while tiny steps are open, with a softer note
- `show my ideas`
- `show me the plan`
- `show the plan as you go` and `stop showing the plan` (the agent follows these from the skill's instructions, so a step update can be missed; it lasts only for the session)
- `that one's done`
- `done 2` and `not today 2` (any number up to 999)
- `how do I get back to it`
- `waiting on NAME for THING` (one line, 100 characters at most)
- `show my top 3`, `change my top 3`, `stop showing my top 3` and `turn on my top 3`
- `give me a tip` and `show all tips`
- `done for today`, `I'm done for today`, `stopping for today`, `I'm stopping now`, `signing off`, `logging off`, `that's all for today`, `bye`, `goodnight` and `good night` (these show the reminder box)
- `stop check-ins` and `check in every 45 minutes` (any number up to 999; the script accepts 5 to 600)

Case, spaces around the message, punctuation at the end and a curly apostrophe do not matter. The hook saves and changes no idea or board line.

For the board phrases (`where was I` to `fill me in` above), the hook also shows you the board in a box. To do this it reads your files and the session logs, and it writes only `numbers.json`, so that "done 2" finds what you saw. It tells the agent that the board is on screen, so the agent does not repeat it and asks you one question about where to pick up. The note to the agent holds the choices for that question, and the topics, marked as data. A choice has the project or topic words, a fixed phrase such as "needs your OK" and the board number at the end. It never holds a session's question or a board line's text. For a Codex session, the topic is your first message, cut to 60 characters. If the board takes more than 5 seconds, fails, or is too long, the hook shows nothing and only points the agent to the skill.

For `show my top 3` and `change my top 3`, the hook draws the top 3 box too, and tells the agent to run nothing. It runs the same code as `fog.py top3` and `fog.py top3 --change`, so it writes the same things: `numbers.json` and the suggestion in `focus.json` that a later "yes" keeps. It never writes `settings.json`. The phrases that change a setting (`stop showing my top 3`, `turn on my top 3`, `check in every 45 minutes`, `stop check-ins`) are not drawn by the hook. The hook tells the agent to load the skill with the Skill tool first, and then run the command. The hook answers a bare "change" only right after the saved box at session start. After a box from `show my top 3`, the agent is told to run `top3 --change`.

For `give me a tip` and `show all tips`, the hook draws the tip box. It writes at most which tip was shown last, in `focus.json`.

For these phrases it tells the agent to load and use `brain-fog-horn:brain-fog-horn`, not work-plan or another skill. When the hook draws a box, its note says the box is on screen. The reminder box needs no skill. `that one's done`, `done 2`, `not today 2`, `how do I get back to it` and `waiting on NAME for THING` also occur in coding talk. For these five, it tells the agent to use the skill only if you are clearly talking about your ideas or board, and else to carry on. `waiting on ... for` followed by a duration or a bare number (`for 5 minutes`, `for 30`) is left alone. The agent still makes the final choice. Extra words, or `what was I working on`, are left alone. Another short line shaped like `waiting on ... for ...` also gets the softer note. **Not tested** in a live session. Codex: not supported by this hook.

When the agent runs the board command itself, for example after you name a project to pick up, another hook (`board_hook.py`) shows you that box too. It acts only after a `Bash` call that is exactly this skill's own `fog.py` started as `python3 -I`, `python -I` or `py -3 -I`, with `board` and only `--all`, `--older`, `--ideas` or `--about`. It ignores `--json`, every other command, and any command with `;`, `&`, `|`, `$`, a backtick, a redirect, parentheses, a backslash or a new line. It runs nothing from the command: it shows the command's own output, cut of control characters. It tells the agent only, with fixed words, that the box is on screen, so the agent does not repeat it. Output over 9,000 characters is not shown, and the agent repeats the box instead. It never blocks or changes the result, and exits 0. Not tested in a live session, or on Windows, where a backslash in the path means the hook does nothing. Codex: not supported by this hook.

</details>

## Your files

<details>
<summary>Show what each file holds</summary>

Ideas and the board are plain Markdown files, `ideas.md` and `board.md`. More small files hold what the tool must remember. `settings.json` holds your choices: top 3 on or off, the check-in minutes, focus sound and motion. `focus.json` holds only what the top 3, check-ins and tips need so they do not repeat: today's top 3, a box that waits for an answer, the time of the last check-in and the sessions it already looked at. It also holds a break offer, the session id and time of the last check-in box you closed within 10 minutes with "no", "skip", "ignore" or "ignore it", a counter for the cats and the number of the last tip. It never holds your energy answer word. After "medium" it holds a yes or no mark that cards were offered ([Check-ins](#check-ins)). Three more: `hidden.json` records which sessions you closed on the board, `numbers.json` records which number stood for which item, and `not_today.json` records what you put off until tomorrow. They hold check values and session ids, not your words. Breaks and focus add `wakeup.json`, `tiny.json` and the pane files, [listed above](#what-it-reads-writes-changes-and-deletes). All of them are in a `brain-fog-horn` folder in your home folder. Set `BRAIN_FOG_HORN_DIR` to use another folder. Open them in any editor. You can make `ideas.md` or `board.md` a link to a file elsewhere, such as an Obsidian vault. The script then writes to that file, and puts its short-lived lock and temporary files next to it. None of your ideas or board lines are deleted automatically, with one exception: the [permission prompt](#permission-prompts) hook deletes its own lines when they clear. Pane files are removed as their runs end. An item closes when you say it is done or dropped, or when you tick its box yourself (`- [x]`). A ticked line is not shown as open, and stays in the file. You can type a line by hand, with no id. To close it, say which one, and the agent matches its text.

When the agent asks you for something that will wait, it adds a line under "Waiting on you". When you answer, the agent moves that line to Done, where it is kept. A reply that does not answer it leaves the line open.

The board also reads the session logs of Claude Code and Codex. It only reads them. The board keeps a topic and the last question of each session. Only `/bfh summarize` passes on more: the last few messages of the one session you name. It shows up to 5 sessions that asked something, then counts the rest. If more than 5 asked, the suggested item is always on screen. Sessions that finished in the last day are counted too. It also counts logs it cannot read, and Codex turns that stopped part way (for example after a crash). Codex subagent, security scan and automated runs are left out.

See the Claude Code [architecture diagram](docs/architecture.svg) for how the hooks, the skill and your files fit together. For Codex, which is barely tried live, see the [Codex architecture diagram](docs/architecture-codex.svg). Both also come as a page you can download: [Claude Code](docs/architecture.html), [Codex](docs/architecture-codex.html).

</details>

## Permission prompts

<details>
<summary>Show how waiting prompts are noted</summary>

The plugin has several hooks for Claude Code. This section is about the permission hook (`permission_hook.py`), not the [idea and board hooks](#idea-messages) or the [top 3 and check-in hook](#top-3-and-pulling-back). When a session is about to ask "allow this command?", the hook adds a line under "Waiting on you":

`Fix map zoom: needs your OK. Only noted, nothing approved or blocked. Answer in that session.`

When the board is shown, the line also says how long it has waited, such as `waiting 12 min`, `waiting 3 hours` or `waiting 2 days`. This is worked out each time and not saved in the file. If the recorded time is missing or unreadable, nothing extra shows.

**The line is only a note.** Nothing was approved or blocked. Answer the prompt in that session. Answering or closing the line on the board does not answer the prompt.

- The topic is the title Claude Code generated for the session, cut to 60 characters. That title summarizes your conversation, so check it before you share the file. With no title, and always in Codex, the topic is the project folder's name (the main repository's name in a worktree). The hook never saves message text as the topic.
- Claude's own questions and plan approvals (`AskUserQuestion`, `ExitPlanMode`) get no permission line. The board shows them from the session log.
- A permission line does not hide that session's own row on the board, and closing the line does not either.
- The hook never prints a decision, and never allows, denies or changes anything. The shell that starts it may write errors, such as a missing `py`, to stderr.
- From the request it saves only the session id, the tool name and the helper agent's id. It does not save the command, arguments or paths. It also saves the topic and the time.
- The line clears when the same tool, in the same main or helper agent, finishes or fails. It also clears when a message is submitted, the reply ends or the session ends. That includes messages Claude Code submits itself, such as a background helper's report.
- Clearing deletes the line, only if it is exactly as the hook wrote it and has no note under it. The `check` value on the line records that. If you edit the line, tick it or write under it, the hook leaves it. Close it yourself when you are done.
- If you deny a prompt and the reply stops there, the line can stay until your next message or the session ends.
- Two calls of the same tool by the same agent share one line, so one finishing can clear it while the other still waits.
- **A line can appear when you see no prompt**, for example from a background run or `claude -p`.
- **Network prompts from the sandbox get no line.**
- A copied skill folder (`scripts/install.sh`) holds the script but does not turn on this hook. The plugin install does.
- The hook needs `python3`, `python` or `py` on your path. It starts each of the three that is there, in that order. The first reads the request, and any later one gets nothing and does nothing.
- The command is joined with `;` so that Windows PowerShell 5.1 can read it. The hook is not tested on Windows.

**Tried once:** a real permission prompt in Claude Code on a Mac. **Not tested:** Codex and Windows.

</details>

## Install

<!-- install:begin -->
Pick your platform. Steps expand below. The [Install section of the collection README](../../../../README.md#install) has the full guide.

<details>
<summary><b>Claude Code (terminal CLI)</b> — recommended</summary>

```bash
claude plugin marketplace add evemcgivern/agent-skills
claude plugin install brain-fog-horn@evemcgivern-skills
```

The `brain-fog-horn` plugin holds this skill and its hooks and commands. Run it as `/brain-fog-horn:brain-fog-horn`. Inside a session, the same thing is `/plugin marketplace add evemcgivern/agent-skills`, then `/plugin install brain-fog-horn@evemcgivern-skills`.

Update later with `claude plugin marketplace update evemcgivern-skills`, then `claude plugin update brain-fog-horn@evemcgivern-skills`.

To install only this skill, copy it from a clone of the repo:

```bash
git clone https://github.com/evemcgivern/agent-skills.git && cd agent-skills
scripts/install.sh brain-fog-horn   # into ~/.claude/skills/brain-fog-horn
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
scripts/install.sh --target codex brain-fog-horn   # into ~/.agents/skills/brain-fog-horn
```

Add `--project <repo-path>` to install into that repository's `.agents/skills/brain-fog-horn/` instead. Or copy this folder by hand to `~/.agents/skills/brain-fog-horn/`, or `.agents/skills/brain-fog-horn/` in a repository; keep every file in it together. Start a new session and invoke the skill by name. See the [Codex skills docs](https://developers.openai.com/codex/skills-and-plugins).

**Limit:** In Codex only `$fog wakeup`, `$fog cards` and a focus timer were tried, once, from a copied skill in Full Access. A copied skill folder turns on no hooks. Optional hooks for permission notes, top 3 and check-ins are not tested.

The names are `$brain-fog-horn`, `$bfh` and `$fog`. The two short ones are small skills inside this folder, in `codex-aliases/`, so there is nothing more to copy. `$fog` was tried once in Codex, for a break, cards and a timer. `$brain-fog-horn` and `$bfh` were not tried.

</details>

<details>
<summary><b>Other agents, command line only: Gemini CLI, Antigravity CLI, OpenCode, Cline</b> — works with a limit</summary>

Copy this whole folder to the place your command-line agent reads. Editor extensions and desktop apps are not supported.

- Gemini CLI, Antigravity CLI, OpenCode: `~/.agents/skills/brain-fog-horn/` for personal use, or `<repo>/.agents/skills/brain-fog-horn/` for one repository.
- Cline CLI: `<repo>/.cline/skills/brain-fog-horn/` or `~/.cline/skills/brain-fog-horn/`.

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

## Optional: have it in every session

<details>
<summary>Show the two setups and the Codex file setting</summary>

Do A, B, both or neither. The plugin never edits these files itself. Install the skill first. Each step only adds a short reminder to the agent.

**Back up first.** Copy `settings.json`, `config.toml` or your instructions file before you change it.

**What was tested:** only setup A on Claude Code, and with an earlier, shorter reminder text. Setup B and everything for Codex are not tested.

**If you have many other skills installed, do A or B.** In one test on a Mac with a large skill collection, none of the six phrases tried started this skill without a reminder. With the Claude Code hook in A (earlier reminder text), all six did. With only this plugin loaded, all six did without it. Each was tried once.

### A. A hook

**Claude Code** (tested on a Mac with an earlier, shorter reminder, passed with `--settings`; this exact text, editing `settings.json` and Windows are not tested). Add this to `~/.claude/settings.json` (on Windows, `%USERPROFILE%\.claude\settings.json`). If the file already has `hooks` or `SessionStart`, add the entry inside them. Do not add a second key with the same name.

```json
{
  "hooks": {
    "SessionStart": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "echo 'brain-fog-horn is installed. When the user writes a line starting idea:, or says save that idea, show my ideas, where was I, what was I doing, what is waiting on me, show the board, waiting on NAME for THING, done 2, not today 2, or that one is done, use the brain-fog-horn skill. Do not use it when the user asks what was I working on.'"
          }
        ]
      }
    ]
  }
}
```

Start a new session. To check it, run `/hooks`. To remove it, delete that entry and start a new session.

**Codex** (not tested). Add this to `~/.codex/config.toml`:

```toml
[[hooks.SessionStart]]

[[hooks.SessionStart.hooks]]
type = "command"
command = "echo 'brain-fog-horn is installed. When the user writes a line starting idea:, or says save that idea, show my ideas, where was I, what was I doing, what is waiting on me, show the board, waiting on NAME for THING, done 2, not today 2, or that one is done, use the brain-fog-horn skill. Do not use it when the user asks what was I working on.'"
```

Codex skips a new hook until you trust it: run `/hooks` and approve it. To remove it, delete those lines. If you already keep hooks in `~/.codex/hooks.json`, add it there instead, because Codex warns when both files hold hooks. See the [Codex hooks docs](https://developers.openai.com/codex/hooks).

Removing the plugin does not remove a hook you added.

### B. A prompt to copy and paste

The agent edits your own instructions file. Read the change before you approve it.

**Claude Code** (not tested):

```text
Add this section to the end of my user CLAUDE.md (~/.claude/CLAUDE.md, or the one under CLAUDE_CONFIG_DIR). Do not change anything else. Show me the change and wait for my yes before you save.

## brain-fog-horn
When I write a line starting "idea:", or say "save that idea", "show my ideas", "where was I?", "what was I doing?", "what's waiting on me?", "show the board", "waiting on NAME for THING", "done 2", "not today 2" or "that one's done", use the brain-fog-horn skill. "What was I working on?" is not for brain-fog-horn.
```

**Codex, `AGENTS.md`** (not tested):

```text
Add this section to the end of my global Codex instructions: AGENTS.override.md in my Codex home (~/.codex, or CODEX_HOME) if that file exists and is not empty, otherwise AGENTS.md there. Do not change anything else. Show me the change and wait for my yes before you save.

## brain-fog-horn
When I write a line starting "idea:", or say "save that idea", "show my ideas", "where was I?", "what was I doing?", "what's waiting on me?", "show the board", "waiting on NAME for THING", "done 2", "not today 2" or "that one's done", use the brain-fog-horn skill. "What was I working on?" is not for brain-fog-horn.
```

**Codex, `config.toml` instead** (not tested). Use this or `AGENTS.md`, not both:

```text
Edit config.toml in my Codex home (~/.codex, or CODEX_HOME). Add the text below to the top-level key developer_instructions. A top-level key goes above the first [table] line. If the key already exists, keep its text and add this after it. Do not change anything else. Show me the change and wait for my yes before you save.

When the user writes a line starting "idea:", or says "save that idea", "show my ideas", "where was I?", "what was I doing?", "what's waiting on me?", "show the board", "waiting on NAME for THING", "done 2", "not today 2" or "that one's done", use the brain-fog-horn skill. "What was I working on?" is not for brain-fog-horn.
```

To undo B, delete the text you added.

### Codex: let it write your files

If you run Codex with `sandbox_mode = "workspace-write"`, it may refuse to write outside the project, or ask each time. You can allow the data folder in `config.toml` (not tested). Replace the path with the full path of your `brain-fog-horn` folder:

```toml
[sandbox_workspace_write]
writable_roots = ["/full/path/to/brain-fog-horn"]
```

If `[sandbox_workspace_write]` or `writable_roots` already exists, add to it.

</details>

## Optional: permission prompts in Codex

<details>
<summary>Show the Codex hook setup</summary>

**Codex on Windows is not supported yet. Do not add these hooks there.** On macOS this is not tested. This makes Codex run the same script. Install the skill first.

Add this to `~/.codex/hooks.json` (or `hooks.json` under `CODEX_HOME`). If the file already has `hooks`, add each entry inside it. Replace each path with the full path of your installed skill folder. A personal install is in `~/.agents/skills/brain-fog-horn`.

```json
{
  "hooks": {
    "PermissionRequest": [{"hooks": [{"type": "command", "command": "python3 -I \"/full/path/to/brain-fog-horn/scripts/permission_hook.py\"; exit 0", "timeout": 10}]}],
    "PostToolUse": [{"hooks": [{"type": "command", "command": "python3 -I \"/full/path/to/brain-fog-horn/scripts/permission_hook.py\"; exit 0", "timeout": 10}]}],
    "UserPromptSubmit": [{"hooks": [{"type": "command", "command": "python3 -I \"/full/path/to/brain-fog-horn/scripts/permission_hook.py\"; exit 0", "timeout": 10}]}],
    "Stop": [{"hooks": [{"type": "command", "command": "python3 -I \"/full/path/to/brain-fog-horn/scripts/permission_hook.py\"; exit 0", "timeout": 10}]}],
    "Interrupt": [{"hooks": [{"type": "command", "command": "python3 -I \"/full/path/to/brain-fog-horn/scripts/permission_hook.py\"; exit 0", "timeout": 3}]}],
    "SessionEnd": [{"hooks": [{"type": "command", "command": "python3 -I \"/full/path/to/brain-fog-horn/scripts/permission_hook.py\"; exit 0", "timeout": 3}]}]
  }
}
```

Run `/hooks` and approve the new hooks. Codex skips them until you do.

To remove them, delete those entries. Remove them before you move or delete the skill folder. See the [Codex hooks docs](https://developers.openai.com/codex/hooks).

</details>

## Optional: top 3 and check-ins in Codex

<details>
<summary>Show the Codex hook setup</summary>

**Codex on Windows is not supported yet. Do not add these hooks there.** This is not tested. Codex has `SessionStart` and `UserPromptSubmit` hooks that can show a message, so the same script can run there. Install the skill first. The hook writes only `focus.json`, `numbers.json` and, for a missed time up, one mark in a pane file in the data folder, and never `settings.json`. It never edits your own files. Codex shows a hook's message as a warning, so the boxes may look different there. Nothing in Codex is tried live.

Add this to `~/.codex/hooks.json` (or `hooks.json` under `CODEX_HOME`). If the file already has `hooks`, add each entry inside it. Replace each path with the full path of your installed skill folder.

```json
{
  "hooks": {
    "SessionStart": [{"hooks": [{"type": "command", "command": "python3 -I \"/full/path/to/brain-fog-horn/scripts/focus_hook.py\"; exit 0", "timeout": 8}]}],
    "UserPromptSubmit": [{"hooks": [{"type": "command", "command": "python3 -I \"/full/path/to/brain-fog-horn/scripts/focus_hook.py\"; exit 0", "timeout": 8}]}]
  }
}
```

Run `/hooks` and approve the new hooks. To remove them, delete those entries. Without the hook, "show my top 3" and "check in every 45 minutes" still work through the skill, but no box appears by itself.

</details>

## Known limits

<details>
<summary>Show the known limits</summary>

- **Not medical advice. Not clinically tested.** There is no claim that it works or that it treats anything.
- **Not fully private.** The plugin has no network calls and no telemetry. But whatever the agent reads, including your ideas, the board and session summaries, goes to your model provider. `/bfh summarize` also sends the last few messages of one session to your model provider.
- **Session log formats may change.** Claude Code and Codex do not promise them. Session lines can be wrong or out of date. The board counts the logs it cannot read.
- **Permission prompt lines have had one live try**, in Claude Code on a Mac: a line appeared, showed its waiting time and cleared after the answer. Codex is not tried. They need the plugin in Claude Code, or [the optional hooks in Codex](#optional-permission-prompts-in-codex). A line can stay too long or clear too soon. See [Permission prompts](#permission-prompts).
- **Top 3 is tested with made-up data only.** Check-ins had one live try in Claude Code. A live Claude Code session start, Codex and Windows are not tried. The check-in box shows on a message, so it cannot appear while you are away.
- **Windows is not tested.**
- **Breaks and focus have had one live try**, in macOS Terminal ([what was seen](https://github.com/evemcgivern/agent-skills/blob/main/docs/superpowers/trials/2026-12-07-macos-pane-trial.md#build-try)). In Claude Code: the dot, the maze, cards, tiny steps, the cleanup walk and the focus timer. In Codex: the dot window opening, cards, a focus time up and the closing line after `g`.
- **Not seen live:** "simpler" in Codex, `m = 5 more minutes`, the 3 quiet seconds rule, the tiny steps "help" offer, "still" and "motion off", the 60 second card, the check timer's time up and notification (its window opened in a fog-study try), the maze or the dot to the end in Codex, tmux and iTerm splits, and a data folder with spaces or quotes.
- **Windows, WSL and Linux are not tried** for breaks and focus. Only automated tests cover them.
- A window closed hard may send no cancel notification.
- On macOS, WezTerm and kitty open a new Terminal window, because the macOS row comes first.
- A notification can be easy to miss. In the macOS trial it was listed under "Script Editor".
- Closing a Terminal window that is still running asks you to confirm "Terminate".
- **The resume command has not been tried live.** `claude --resume ID` and `codex resume ID` were not run, and the tests use made-up logs. For Claude Code, the folder is the first one in the log that matches where the log is filed, which is not a documented format. Two folders can match the same name. If the session is not found, try the folder you started it in. The command is not checked against a folder that was moved or deleted.
- A line marked "Claude Code and Codex" gets the command for one of the two, named in the answer.
- **Codex is barely tested.** Only `$fog wakeup`, `$fog cards` and a focus timer were tried inside Codex, in Full Access, so no permission prompt was seen. The released 0.2.0 plugin hooks were installed too, so the new message-hook behaviour was not tried there. Other agents are not tested. The board reads Codex logs.
- A phrase can fail to start the skill, above all with many other skills installed. See setup A and B.
- The phrases work only inside a session. Nothing reminds you while the agent is closed, except a timer pane you already opened.

</details>

---

So far I have only tried it on my own Mac, so treat it as an early version.

**Not medical advice.** That covers the tool, its messages and this README. It is not clinically tested. It does not diagnose or treat anything. Take symptoms or sleep changes to a clinician.
