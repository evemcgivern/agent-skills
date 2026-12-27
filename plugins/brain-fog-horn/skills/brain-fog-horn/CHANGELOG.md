# Changelog: brain-fog-horn

## [0.7.0](https://github.com/evemcgivern/agent-skills/compare/brain-fog-horn-v0.6.0...brain-fog-horn-v0.7.0) (2026-12-27)


### Features

* **brain-fog-horn:** add /options command ([#189](https://github.com/evemcgivern/agent-skills/issues/189)) ([0e653f9](https://github.com/evemcgivern/agent-skills/commit/0e653f9d635242a7244786977ca95c244b9d174f))

## [0.6.0](https://github.com/evemcgivern/agent-skills/compare/brain-fog-horn-v0.5.0...brain-fog-horn-v0.6.0) (2026-12-24)


### Features

* **fog:** add /fog-bg and open session list ([#182](https://github.com/evemcgivern/agent-skills/issues/182)) ([4009cab](https://github.com/evemcgivern/agent-skills/commit/4009cab861d0b9185127d0eaf945ce60d64e6a60)), refs [#181](https://github.com/evemcgivern/agent-skills/issues/181)

## [0.5.0](https://github.com/evemcgivern/agent-skills/compare/brain-fog-horn-v0.4.0...brain-fog-horn-v0.5.0) (2026-12-10)


### Features

* **brain-fog-horn:** rank top 3 by top of mind ([#160](https://github.com/evemcgivern/agent-skills/issues/160)) ([ed2af1f](https://github.com/evemcgivern/agent-skills/commit/ed2af1f27ce1cfec460a0c7335afb2a1ba89f145))


### Bug Fixes

* **brain-fog-horn:** drop box side borders ([#162](https://github.com/evemcgivern/agent-skills/issues/162)) ([379bc00](https://github.com/evemcgivern/agent-skills/commit/379bc00bd83983241bce8b6eb35df1738508269d)), closes [#161](https://github.com/evemcgivern/agent-skills/issues/161)

## [0.4.0](https://github.com/evemcgivern/agent-skills/compare/brain-fog-horn-v0.3.0...brain-fog-horn-v0.4.0) (2026-12-08)


### Features

* **fog-study:** add the study companion ([#151](https://github.com/evemcgivern/agent-skills/issues/151)) ([a291461](https://github.com/evemcgivern/agent-skills/commit/a2914616e7478582b19aec8af98248c76de0095f))
* The 10-minute check pane now also says `Answer in chat: "where am I?"` at time up.
* After the 10-minute check, the next check-in waits a full interval.
* A check-in box closed with "no", "skip", "ignore" or "ignore it" within 10 minutes is noted in `focus.json`, so fog-study's "skip" does not also skip a study piece.

## [0.3.0](https://github.com/evemcgivern/agent-skills/compare/brain-fog-horn-v0.2.0...brain-fog-horn-v0.3.0) (2026-12-07)


### Features

* **brain-fog-horn:** add breaks and focus ([#147](https://github.com/evemcgivern/agent-skills/issues/147)) ([3e112fb](https://github.com/evemcgivern/agent-skills/commit/3e112fb3f233860e508a6bd3c8de1e1b0a31edd6))

## [0.2.0](https://github.com/evemcgivern/agent-skills/compare/brain-fog-horn-v0.1.0...brain-fog-horn-v0.2.0) (2026-12-07)


### Features

* **brain-fog-horn:** add focus plugin ([#134](https://github.com/evemcgivern/agent-skills/issues/134)) ([b771a65](https://github.com/evemcgivern/agent-skills/commit/b771a658885e0513646f8ac51474334e791e3c5a)), closes [#126](https://github.com/evemcgivern/agent-skills/issues/126)

## 0.1.0

- Correct the research claims in the tips, the README and `SOURCES.md` after a citation check. A label with no source now says "No source listed".
- Restyle the page and the phrase search: call-out boxes, shaded table rows, rows as cards on a phone, a dark mode. Colour is never the only cue. Not tried on a real phone or with a screen reader.
- Add `$bfh` and `$fog` for Codex: two small skills in `codex-aliases/` that hand over to this skill. The hooks read `$bfh`, `$fog` and `$brain-fog-horn` like the slash forms. Not tried in Codex.
- Roll up the install steps under "Claude Code" and "Codex" in the README and on the page, and the two diagrams on the page.
- Rename a cut-off `focus.json` (starts with `{`, not valid JSON) to `focus.json.damaged` and start a new one, so top 3, tips and check-ins do not stay off. Nothing is deleted. Not in `~/.claude` or `~/.codex`.
- Answer "show me the plan" with at most 5 numbered steps for the work under way. Finished steps stay with ✅. No file is written and no command runs. Not tried live.
- Add step updates, off until you say "show the plan as you go": each finished step ends with that list until "stop showing the plan". It is an instruction to the agent, so it can be missed, and it lasts only for the session. Not tried in Codex.
- Turn "decide on" and a list of issue numbers into one plain question per item, each with 3 options and "Other". Reads the items only. Afterwards it asks whether to do the picks, save the list or do nothing. Not tried live.
- Save ideas to one Markdown file, and close them when you say so.
- Save a message that starts `idea:` with a Claude Code plugin hook, which never blocks it. The same hook points a few whole phrases, such as "where was I?", to the skill. Tried live on one Mac, not on Windows.
- Show the board as a box, grouped by status: needs you, waiting on someone else, finished, ideas. Needs you has its own double-line frame. The box shows phrases to say, not command lines.
- Cut long questions at a whole word, and show a question repeated in one folder once.
- Show the board in the box for "where was I?" and "show the board" from the plugin hook, which writes only the number file. Tried live on one Mac, not on Windows.
- Show one project's items and ideas when you name it. A plugin hook shows the box when the agent runs the board command, so the agent does not repeat it. Tried live on one Mac, not on Windows.
- Pre-approve the skill's own script, and only that script, with `allowed-tools`, so showing the board does not ask for permission. Tried on one Mac; the hidden-command check was not tried in an interactive window.
- Show what is waiting on you and on someone else, including Claude Code and Codex sessions.
- Show, when you pick an item, the command that reopens its session. The tool never runs it. The command has not been tried live.
- Name one item to start with, show how long it has waited, and offer it first when asking where to pick up. A permission prompt comes before a question. Choices name the topic and what it needs, 4 at most.
- Number every item the board shows, so "done 2" closes the item you saw. A number goes to another item only after 14 days off every board. If the item changed, nothing is closed and you are asked. "Not today" hides an item until tomorrow and deletes nothing.
- Keep the board short: what needs you, and one count line for each other group. "Show the whole board" lists them all, but questions that waited 3 days or more stay a count line.
- Show ideas and sessions as 5 short bullets, with a count of the rest. Write replies in short, plain sentences.
- Show permission prompts on the board with an observe-only hook, which deletes its own lines when they clear. Codex on Windows is not supported yet. Tried live on one Mac, not on Windows.
- Show your top 3 in a double-line box at session start, or suggest the 3 that have waited longest and ask yes, a new order or ignore. The list lasts until the end of the day. If you saved a top 3 today, say on a session's first message when your #1 is in another session, and offer to go back. A small settings file holds the choice. Never blocks a message. Tested with made-up data; a live session start and Codex are not tried.
- Add an energy check-in: one CHECK-IN box that asks about energy or offers a break, on the next message after the minutes you set. Off until you set them ("check in every 45 minutes", "stop check-ins"). Low suggests one small thing or a break. No answer is stored, and no health claims are made.
- Fix the top 3 and check-in boxes after review: show the top 3 only in a new session, never hold back or change a message (a note tells the agent a reply box was shown), keep one suggestion for each session, cap board numbers at 999, write nothing to stderr, stop a cut-off hook from leaving lock or temporary files, and make `top3 --yes` and `--order` save the list that was shown.
- Put a small cat in the CHECK-IN box (two cats take turns, only a counter is stored) and show a BREAK TIME box with a sleeping cat for "take a break". No timer runs.
- Make the TOP 3 boxes lighter: the action comes first, then one short row for each item (`1. Topic  (8 days)`), never wrapped, without the question text. The board number shows only when it differs from the row number. The pull-back box and the list use the same layout, in a double-line frame.
- Label each TOP 3 row with its project (the folder name of the working folder) instead of a clipped sentence from the first message. Without a project the row shows the topic, then "Untitled". Add an `Ideas: N open` line, a count only, when you have open ideas.
- Name each "where was I?" choice by its project (the folder name of the working folder), as the top 3 rows do, instead of a clipped sentence. Same fallback to the topic. The shape of the choices, the question text and "Something else" are unchanged.
- Add a short summary to every TOP 3 row, pull-back box and "where was I?" choice: `Project - keywords`, with up to 4 keywords from the topic, filler words and the project name left out. No model is called, and a row never wraps: the words are cut first, then the project. A row with no usable words shows only the project.
- Move the `Ideas: N open` line to just above the "where was I?" lines, after a blank row. Call a session started in your home folder "Home" instead of your account name.
- Widen the small boxes (TOP 3, CHECK-IN, BREAK TIME and the pull-back box) from 42 to 48 columns, so rows keep more keywords. "Or say \"where was I?\" for the full board." is now one line. The board keeps its 52 columns.
- Tell the agent how to reply when a box handled a message ("yes", an order, "ignore", "low", "medium", "high", "break"): one short line such as "Your top 3 is saved.", and no "what did you mean?". The message is still never held back.
- Let you change a saved top 3. A saved box shows `("change" to update)`. Say "change" as the next message, or "change my top 3" (`top3 --change`), to get a fresh suggestion. Your saved list stays until you answer: "yes" or an order replaces it, and "ignore" keeps it.
- Add a "What you can say" section near the top of the README: every phrase in tables, grouped by what it does, with the words that work only after a box marked.
- Add optional tips, off until you ask. Say "give me a tip" for the next one (`tip`), "show all tips" for the short list (`tip --all`), or `tip N` for tip N. Six fixed tips, each in a TIP box with its source and how strong the evidence is, and "Not medical advice." Nothing shows on its own: not at session start, in a check-in or in another box. The link is plain text and is never opened. The only thing stored is a small whole number, which tip was shown last. Tested with made-up data.
- Treat "I'm lost", "what next?", "refresher", "catch me up" and "sort me out", and the British phrasings "where did I get to?", "where am I up to?", "I've lost the plot", "I've lost my thread", "I'm all over the place", "I'm all over the shop", "I'm in a muddle", "bring me up to speed", "give me the gist" and "fill me in", like "where was I?": the board, then one question about where to pick up. "orient" and "what was I working on?" stay with work-plan.
- Show the tip box from the plugin hook, so the agent cannot answer "give me a tip" with a tip of its own. Tips show a short source name and a link, and `SOURCES.md` holds the full source of every tip.
- Add `/brain-fog-horn:bfh PHRASE` in Claude Code. It means the same as the phrase alone, for example `/brain-fog-horn:bfh give me a tip`. `/brain-fog-horn:fog` is the same. `/bfh` and `/fog` work too: they are two small shortcut skills, not plugin commands, because the short name of a plugin command gave "Unknown command". They are left out of the skills index and `scripts/install.sh`. Tried with `claude -p` on 2.1.337: `/fog`, `/bfh` and `/brain-fog-horn:fog` each ran, with one tip box. The interactive window is not tried with these skills.
- Add `/brain-fog-horn:bfh summarize TARGET`. It reads the last few messages of one session (`recent`) and gives a short plain summary. This is the first time the tool passes on the messages of a session, not only its last question. The README and `SECURITY.md` say so.
- Add `next: TEXT`. It saves a line marked `Next step:` for the project. The box that pulls you back to a project shows the newest one. The check-in boxes say you can add one before you leave.
- Show the newest next step under each row of the top 3. Show a small `NEXT STEP` reminder box when you say "done for today", "signing off", "bye" or "goodnight" as a whole message.
- Draw the top 3 box from the message hook for "show my top 3" and "change my top 3", so the agent runs no command and no permission prompt appears. The settings phrases, and `/bfh`, tell the agent to load the skill first, so its one-script approval applies. A summary runs one command, not three. Tried with made-up data; a live session is not tried.
- Make the board shorter. The suggested item shows once, on the START HERE line, and not again as a row. One line in the box says session lines may be out of date, in place of a note on every row. A row is cut to 2 lines. The "Where do you want to pick up?" choices end with the board number, so a menu that numbers its own options does not show two. "Show my top 3" is a choice when there is room.
- Call the home folder "Home" everywhere, not the name of your account, also for old lines (they are shown as "Home" and not rewritten). A next step saved in the home folder now shows under its top 3 row and in the pull-back box. A saved next step says `NEXT STEP SAVED`.
- Take "I" and "me" out of the boxes ("This seat stays warm.", "Or ignore this and carry on."). After a box, the agent adds at most one short new line, and a summary says "the assistant", never "I". The line about session lines being out of date comes only from the script's board and session list.
- "break" or "take a break" works once, as your very next message after you answered "low", "medium" or "high". The top 3 box asks for an order in plain words: "Or type an order, like 2 1 3."
- When your words fit more than one session, `summarize` lists each match with its age ("2 days ago") and short title, newest first, so you can pick one. A summary runs `recent` directly and does not look the board up first.
- Change the replies to a check-in answer. Low shows a still picture of a clock, "A short break may help" and one small thing. Medium says to look away from the screen for 15 to 30 seconds, then carry on. High shows a small sun and your longest-waiting item. There is no research behind the look-away line or the high reply, and the pictures are only decoration. No timer runs.
- Add an architecture diagram, `docs/architecture.html` with an `architecture.svg` copy. It shows that the hook scripts draw boxes on your screen without a command from Claude, and that only `summarize` reads the last messages of one session.
- Add a Codex architecture diagram, `docs/architecture-codex.html` with an `architecture-codex.svg` copy. It shows the skill running its script in Codex, and marks the path as not tried live. It says permission notes, top 3 and check-ins need optional hooks there, and other hook boxes are not supported.
- Tell the agent to add nothing after a box: "The box is the whole reply. Add nothing." This covers the check-in answers, the top 3, the break box, the next step reminder, the pull-back box and the board. A box that asks one question keeps that question.
- Shorten the pull-back box: it ends with `Say "go back" to open it.` and `Or ignore this and carry on.` A session that has just shown its top 3 at start gets no pull-back box on its first message, so #1 is not shown twice.
- Show the real question of the waiting item in the CHECK-IN replies to "low" and "high": `Board 6: What would you like to do?`, cut to two lines, without the project name. A permission prompt keeps its project name.
- Change the box for "done for today" and "bye" when a next step for this project is already saved today: it says the step is saved and quotes it, and does not ask for another. Otherwise the reminder box stays.
- Redraw the still clock in the reply to "low" as a round, even face with the hands at 3 o'clock, and line up the cat's bed in the BREAK TIME box. A test checks that each picture has one width and fits 44 columns.
- Show the start time of each session in the list for "more than one session matches", such as `9 days ago, 2:15 pm`, so two sessions of one age differ. The summary opens with the title of the session that was picked. If a log has no time, the row says when it was last used.
- Make the "more than one session matches" list a normal answer: `recent` prints it and exits 0, so Claude Code does not show a red failure. Other refusals still exit 1.
- Leave next steps out of the idea count in the top 3 box and on the board. A next step is still saved in the ideas file, and `show my ideas` still lists it.
