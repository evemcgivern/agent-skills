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
