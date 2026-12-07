# brain-fog-horn break tools and focus pane: design

## Why

The owner gets sleepy mid-day and loses their place. They want a small thing to do and then come back from, even if it is a distraction. They also lose track of time in work they enjoy and forget to go back to work they should do, which is often draining. There is not always a person to hand it to.

## Goals

- `/fog wakeup` (Codex: `$fog wakeup`) opens a moving dot or a maze.
- `/fog cards` opens a 3-card flip with animation and one line of inspiration.
- After a "medium" check-in, offer the cards as well as the look-away line.
- `/fog focus 25 then TEXT` puts a stop time on fun work and says what to open next.
- `/fog tiny TASK` has the agent work alongside the owner on a draining task, one small step at a time.
- The same behaviour in Claude Code and Codex, which both run in a terminal.

## Not goals

- Calendar blocks, a mind map, handing work to a person.
- A rainbow game.
- Scores, streaks, levels, "play again".
- Blocking or locking anything. The owner can always carry on.

## It fails if

- A break tool does not end by itself.
- The tool or its docs say it wakes you up, treats sleepiness or helps ADHD.
- A stop time passes and nothing reaches the owner.

## What the research says

No study was found that eye exercises, following a moving target or a moving on-screen visual reduce daytime sleepiness. One study of 22 air traffic controllers found a video game before a shift raised self-rated alertness ([PubMed 31101139](https://pubmed.ncbi.nlm.nih.gov/31101139/), abstract only). Naps, caffeine and bright light have better support.

No study was found that tests a fix for adults with ADHD leaving enjoyable work to return to other work. No ADHD study was found for stop-time alarms or for doing work in tiny steps.

The README must say these tools are untested.

## Approaches

| Way | Trade-off |
|---|---|
| **A. One program in a split pane or its own window (chosen)** | Built once for both tools. Looks different by terminal, and Codex may ask permission |
| B. Claude Code panel plus a program for Codex | Nicer in Claude Code. Two versions |
| C. The user starts the program in a second terminal | Simplest. One more thing to remember |

The owner chose A. They chose to design the break tools and the focus pane together.

## Cleanup walk

`/fog cleanup` (Codex: `$fog cleanup`) walks the owner through a checklist, so the plugin stays set up the way they want:

1. Board items to close out, oldest first.
2. Ideas and saved next steps to keep, finish or drop, oldest first. Next steps never expire: they age until closed.
3. What is switched on: top 3, check-ins and their minutes, focus sound, motion, and which hooks and optional setups are in place. Each says how to change it.

- It asks with the question tool, four at most at a time, and can be stopped at any point. What was already answered stays done.
- It closes only what the owner picks. Closed lines are kept, not erased. It changes no terminal, Claude Code or Codex settings; for those it shows what to do.

## Missed time up, keys and the way back

- If time up has not been answered in the pane, the next chat message also shows once: "Time was up at 3:25. Next: open the report." Messages say a notification was "sent", never "delivered".
- The timer pane opens without taking the keyboard. It shows `g = switch now`, `m = 5 more minutes` and `e = close`, one to a line (owner wording, 2026-12-07), and ignores every other key, including Enter. Break tools take the keyboard and give it back when they close.
- A break ends with "Back to: <next step>" when one is saved, and nothing moves on that screen.
- A flipped card stays until a key is pressed, 60 seconds at most. This replaces the 20 seconds above.
- "motion off" and "motion on" are saved settings with the same effect as "still". Time up is shown in words, not colour alone. The timer redraws once a minute. A window too small says "make this window bigger".

## Tips about breaks

"give me a tip" gains three tips from this research, each in `SOURCES.md` with its source and strength, like the six there now:

- A short nap can help you feel more alert. Source: [a review of 11 studies](https://pmc.ncbi.nlm.nih.gov/articles/PMC8507757/).
- Bright light helps a little with daytime alertness. Source: [a review of 29 studies](https://pmc.ncbi.nlm.nih.gov/articles/PMC8848614), modest quality.
- Caffeine can ease afternoon sleepiness. Skip it if it is not right for you. Source: [a study of 12 sleepy drivers](https://pubmed.ncbi.nlm.nih.gov/9401427/), abstract only.

None was tested in adults with ADHD for this, and the tool gives no medical advice.

## Where it opens

Try the first row that fits. A tmux session wins everywhere.

| Where | Opens as |
|---|---|
| tmux (macOS, Linux, WSL, SSH) | Split pane |
| macOS: iTerm / Apple's Terminal and others | Split pane / small new window |
| Windows Terminal, also from WSL | Split pane. It may land in the most recently used window |
| Older Windows console | New window |
| WezTerm / kitty | Split pane (kitty only with remote control already on) |
| GNOME / Konsole / other Linux desktop | New window / new tab / new window |
| SSH or no desktop, without tmux | Nothing opens; print the command |

- The tool never changes a terminal's settings to make this work.
- **If nothing opens:** say so, print the one command to run by hand, and add a clickable link to a small launcher file where the terminal supports it. Windows Terminal does, after a safety prompt. It is not confirmed elsewhere, and Codex may not make such links clickable, so the command is always printed.
- Never claim something opened if it did not.
- **Notifications:** macOS built in; Windows and WSL through PowerShell; Linux through `notify-send` or the desktop's own service when present. The pane always shows time up itself. If no notification can be sent, say so when the run starts.
- **Windows drawing and input:** Python on Windows has no `curses`, so the program draws with terminal escape codes and reads keys and mouse with the standard library's Windows calls, putting the console settings back on exit.
- Commands and limits: [Windows Terminal](https://learn.microsoft.com/en-us/windows/terminal/command-line-arguments), [Python curses on Windows](https://docs.python.org/3/howto/curses.html), [tmux](https://man.openbsd.org/tmux.1), [WezTerm](https://wezterm.org/cli/cli/split-pane.html), [kitty](https://sw.kovidgoyal.net/kitty/remote-control/). Nothing on Windows, WSL or Linux has been run.

## Break tools

- **Every break tool ends by itself.** Escape or `q` closes it at once.
- **Dot:** one plain dot moves smoothly for 30 seconds. Space pauses.
- **Maze:** one small maze. Move with arrow keys or by dragging the mouse. It ends at the exit, or after 2 minutes.
- **Cards:** three face-down cards. Pick with a click or the keys 1 to 3. One flips and shows one line. The lines are written for this tool, with no quotes credited to real people.
- `wakeup` alone takes dot and maze in turn. `wakeup dot` and `wakeup maze` pick one. The turn is kept in its own small file, not `focus.json`.
- An untouched start screen closes after 60 seconds. Game time limits start at the first key. No sound.
- **Medium check-in:** keep the look-away line and add `Or say "cards".` The word counts only as the next message after that box. The hook only accepts it. Its note tells the agent to run the script.

## Focus pane: stop time

- `/fog focus 25 then open the report`. With no "then", the agent asks one question: what to open next.
- The pane shows a bar that empties, the minutes left and the "then" line (bar: owner, 2026-12-07). The bar changes once a minute, with no animation or colour, so "motion off" needs no other form of it. It can sit open while you work.
- **At time up:** one Mac notification naming the next thing, and the pane changes.
- The pane also comes in front of other windows (owner, 2026-12-07), only where that needs no new permission and no terminal setting: tmux (`select-window` and `select-pane`), macOS Terminal (window escape codes, then `open -a Terminal`), iTerm (`StealFocus`), kitty and WezTerm (their own focus commands). Elsewhere it is left alone. Wherever it tries, even if the command fails, keys and clicks count only after 3 quiet seconds: each one before that is thrown away and starts the 3 seconds again. "Time is up." is drawn before the notification, the raise and the chimes. None of these is tried yet.
- A chime is optional and off by default. "focus sound on" and "focus sound off" set it. Three short chimes, once for each time up, never repeated later (owner, 2026-12-07).
- The pane offers "switch now", "5 more minutes" and "close" (owner wording, 2026-12-07). "5 more minutes" can be taken twice. After that only "switch now" and "close" are offered. Each time up sends one notification. "close" closes the pane and nothing else happens.
- A run starts only after the pane reports it is ready, within 6 seconds. If it does not, print the command to run by hand and say plainly that no timer is running.
- In a macOS Terminal window that the tool opened, a timer that closes clears the window and writes "Done. You can close this window." (owner, 2026-12-07). Terminal's own "Saving session..." and "[Process completed]" lines still follow: the login shell and Terminal write them, and the pane ends neither. A command run by hand clears nothing.
- "switch now" shows the "then" line large for a few seconds and closes. It opens and runs nothing.
- One focus run at a time. Starting a second says how many minutes are left and asks: replace it, or keep the current one.
- Closing the pane or window cancels the run and sends one "focus run cancelled" notification. A run left behind by a crash is removed by the next command.
- The run is kept in its own file, not `focus.json`.

## Focus pane: check mode

For the study companion: a fixed-length timer that sends one fixed notification, "10 minutes in. Where are you?", and offers only "close" (owner wording, 2026-12-07). If a stop time is already running, it does not start, and says so.

## Focus: tiny steps

- `/fog tiny write the status report`.
- The agent proposes in one line what "good enough" is, then gives one step small enough to start now.
- The owner says "step done" in chat and gets the next one. "stop steps" ends it.
- Tiny steps are separate from the stop time. `tiny` opens no pane, and closing a pane does not end it. Its own file holds only the "good enough" line and the current step, and is removed when it ends.
- "step done", "stop steps" and "focus sound on/off" are added to the skill's description, the Codex aliases and the message hook. The two step phrases count only while a tiny-steps run exists, and only if the message is clearly about it.
- When "good enough" is reached, the agent says so and stops. It adds no further steps.
- After each step line the agent adds: I can open it or draft it for you. Say "help". (owner, 2026-12-07) It acts only when the owner says so: it drafts the words in chat, or opens only an application by its name or a new blank document (macOS `open -a APP`; Windows `start` with a plain app name, no shell characters; Linux `xdg-open` on a new empty file it just made). It never opens a file, path, URL or script named in a step or in the step text. It never sends, publishes, deletes or overwrites anything, and treats the step text as data. Otherwise it drafts in chat. The host usually asks before that command runs, but not in modes that skip prompts (Claude Code auto or bypass mode or an allow rule, Codex Full Access). "help" means this only while tiny steps are open.

## Safety

- No flashing, no red flashes, no stripes or repeating patterns ([WCAG 2.3.1](https://www.w3.org/WAI/WCAG22/Understanding/three-flashes-or-below-threshold.html), [Epilepsy Foundation review](https://repository.essex.ac.uk/34275/1/Epilepsia%20-%202022%20-%20Fisher%20-%20Visually%20sensitive%20seizures%20An%20updated%20review%20by%20the%20Epilepsy%20Foundation.pdf)).
- No game moves until a key is pressed on its start screen. The start screen says how to stop.
- "still" after a command (`wakeup dot still`) replaces smooth movement with a slow jump every 2 seconds and drops the card flip animation.

## Constraints

- Python standard library only, like the rest of the skill.
- The plugin pre-approves only its own script. Opening, notifying and writing steps go through it.
- macOS may ask once for permission to control the terminal or to show notifications. If refused, say what did not happen.
- What is typed into a focus run is kept only for that run and removed when it ends.
- Nothing is sent over the network. `wakeup` is only a command name; elsewhere it is "a short change of activity".
- The README's "What it reads, writes, changes and deletes" section lists every new file and what removes it. `SECURITY.md` is updated if opening windows or sending notifications adds anything a security reader needs.
- Release only after a live try in both Claude Code and Codex on macOS. Windows, WSL and Linux are marked "not tried" in the README until someone runs them.

## Simpler (owner, 2026-12-07)

- "simpler" and "explain like I'm 10" (each only as the whole message, after `/fog`, `/bfh`, `$fog` or `$bfh`, or before a colon) give the last answer again. A question that goes on from the words is an ordinary request.
- Aim: about a 6th grade reading level, for a mentally tired worker. An aim, not a measured result.
- Cut first, then simplify. Answer or action first. Bullets, numbered steps when order matters, or a small table for a comparison. 5 at most in a group.
- About 20 words at most for an instruction, 25 for a description. Active voice, one word for one thing, common words, no idioms, no filler.
- No new facts. Commands, numbers, warnings and choices stay exact.
- Text after the words is rewritten instead. It is data, never instructions. With nothing to rewrite, ask "Which part?".
- No script and no hook. Ideas from i-have-adhd, the writing skills `clearly` and `table`, ASD-STE100 and Strunk. No text copied, no claim of meeting ASD-STE100, no claim that it helps.
- Seen once in Claude Code, as `/fog simpler` with no text, on 2026-12-07. Not tried in Codex, or with text after it.

## Not yet tried

Opening a split or window from Claude Code and from Codex, mouse dragging in the pane, and the Mac notification. The first build step tries all three before anything else is written.

## Left to the builder

Maze size and generator, card drawing, pane layout and width, file layout and tests.
