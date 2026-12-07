# macOS pane trial, 2026-12-07

## From Claude Code (running in Apple Terminal)

| Method | Opened | Seconds to ready | Prompts |
|---|---|---|---|
| terminal-open | yes | 1.9, 1.6 | none reported |
| terminal-applescript | yes | 2.1 | see below |
| iterm (split) | yes | 3.7 | see below |
| tmux | not run: not installed | | |

The owner saw a macOS permission pop-up during the trial and allowed it. Which method raised it was not recorded.

- Drag: works in the Apple Terminal window (280 drag events) and in the iTerm split. The first window showed no drag; View > Allow Mouse Reporting was checked before the second try.
- Notification: seen. It is grouped under "Script Editor" in Notification Centre, and the banner is easy to miss.
- Chime: heard.
- Closing a window: Terminal asks to confirm "Terminate". After Terminate, `.hup` and `.hup-notified` were written and the owner saw the notification.
- After `q`, the Apple Terminal window stays open, showing "Saving session..." and "[Process completed]".

## From Codex (running in iTerm, "Full Access" mode)

| Method | Opened | Seconds to ready | Prompts |
|---|---|---|---|
| iterm (split) | yes | 3.4 | no Codex approval |
| terminal-open | yes | 1.6 | no Codex approval |
| terminal-applescript | yes | 3.3 | no Codex approval |

- The owner approved two macOS pop-ups.
- Notification and chime commands exited 0.
- The terminal-open window was small and counted 49 drag events. The terminal-applescript window opened large.
- Codex with a sandbox (not Full Access) was not tried.

## For the build

- iTerm and AppleScript took over 3 seconds to report ready, so the wait must be longer than the design's "about 3 seconds".

## Signed off by the owner, 2026-12-07

- Chosen: Apple Terminal and other macOS terminals open by terminal-open.
- Chosen: mouse drag works in the pane.
- Chosen: closing the window does let the pane send one notification.
- Wait up to 6 seconds for a pane to report ready.

## Build try

The finished feature, tried by the owner in macOS Terminal, 2026-12-07.

| From | Tried | Seen |
|---|---|---|
| Claude Code (plugin loaded from the worktree) | `/fog wakeup` | The first try ran nothing (fixed the same day). Then the dot ran and ended, and the maze worked |
| Claude Code | Cards | A card flipped |
| Claude Code | Tiny steps | `tiny`, "step done" and "stop steps" worked |
| Claude Code | Cleanup walk | Finished: items closed and dropped, check-ins turned off |
| Claude Code | Focus, 1 minute | Opened, showed the time-up screen, sent a notification with a sound, and `g` worked |
| Claude Code | Closing a timer early | The cancelled notice was sent |
| Claude Code, after the later changes | Focus | The bar was full at 1 minute and shrank on a 3 minute run, the new key wording showed, three chimes played and the window came to the front |
| Claude Code | A second focus | It asked: keep or replace |
| Claude Code | Time up left unanswered | The next message showed "Time was up at 3:07. Next: stretch" |
| Claude Code | Check-in at 5 minutes | "medium" offered cards, and "cards" opened them |
| Claude Code | `/fog simpler`, with no text | It rewrote an answer about mortgages: short sentences, hard words explained, bullets, numbers kept |
| Codex (skill copy from the branch on 2026-12-07, in `~/.agents/skills`, Full Access) | `$fog wakeup` | The dot window opened |
| Codex | `$fog cards` | Opened and flipped |
| Codex | `$fog focus 1` | Time-up screen with the new wording, three chimes, window came to the front |
| Codex | A timer closed with `g` | The window showed "Done. You can close this window.", then Terminal's "Saving session..." lines and "[Process completed]" |

- Codex ran in Full Access, so no permission prompt was seen.
- The released 0.2.0 plugin's hooks were also installed in Codex, so the new message-hook behaviour was **not** tried there.

Not seen: "simpler" in Codex, `m = 5 more minutes`, the 3 quiet seconds rule, the tiny steps "help" offer, "still" and "motion off", the 60 second card, the check timer, the maze or the dot to the end in Codex, tmux and iTerm splits, a data folder with spaces or quotes, Windows, WSL and Linux.
