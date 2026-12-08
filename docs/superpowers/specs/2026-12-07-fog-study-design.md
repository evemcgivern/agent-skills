# fog-study (study companion for brain-fog-horn): design

## Why

The owner wants help getting through a big document: small pieces, visible ticks, a check partway through, permission to stop at "good enough", and a sense of someone working alongside.

## Goals

- Break any document (PDF, Word, Markdown, pasted text) into small pieces and tick each one off.
- A "10 minutes in" check.
- About 65% counts as done.
- "Tell me when you finish": the agent hands over one piece and waits.
- A public plugin next to brain-fog-horn, for Claude Code and Codex.

## Not goals

- Quizzes, flashcards or spaced review. Other tools do that.
- Mind maps, scores, streaks.
- Blocking anything. The owner can always carry on or stop.

## It fails if

- The tool or its docs say it treats or helps ADHD, or improves learning.
- Progress is lost between sessions.

## Approaches

| Way | Trade-off |
|---|---|
| **Separate plugin that uses brain-fog-horn's timer pane (chosen)** | Timer built once. Needs both installed |
| A second skill inside brain-fog-horn | One install, but brain-fog-horn grows past keeping your place |
| A standalone plugin with its own timer | Works alone, but the timer is built twice |

The owner chose a companion that is installed alongside brain-fog-horn and reuses its pane.

## How it behaves

- Start: "study FILE". The agent reads the document and proposes pieces, following its headings. Where there are none, it cuts at natural breaks, aiming at about 5 minutes of reading each.
- It asks one question: how many pieces for this sitting, with a recommended number.
- It shows the list with ticks, five rows at most around the current piece, and a count: "3 of 8".
- It gives one piece (where it starts and ends, and one line on what it covers), says "Tell me when you finish", and waits.
- With the first piece of a sitting, and only when brain-fog-horn is installed, it adds one line: Too hard to get through? Say "simpler". Check the original before you act on it. "simpler" during a sitting rewrites the current piece of the document, not the agent's last message.
- "finished" ticks it and gives the next. "skip" moves on without a tick.
- **10 minutes in:** brain-fog-horn's pane runs a 10-minute timer and sends one notification: "10 minutes in. Where are you?" If a stop time is already running, no second timer starts, and the agent says so. The agent loads the brain-fog-horn skill and runs its check-mode timer, so no extra permission prompt is needed. brain-fog-horn's own check-ins are not changed, and the README says they can also appear during a sitting.
- **65%:** when about 65% of the pieces planned for this sitting are ticked (rounded up; a skipped piece still counts as planned), it says that counts as done and offers to stop or go on. It says this once.
- "where am I?" while studying shows the list again. "stop studying" ends the sitting. "forget this document" removes its progress.
- fog-study has its own message hook. "finished", "skip", "where am I?" and "stop studying" count only while a sitting is open. A "skip" right after a check-in box closes the box and leaves the piece. "what next" and "next:" stay brain-fog-horn's.

A sitting's words ("finished", "skip", "where am I?", "stop studying") stop counting after 60 idle minutes. When the 10-minute notification is sent, brain-fog-horn's check-in waits a full interval, and the pane says: Answer in chat: "where am I?".

## What is stored

For each document: its path or a title, the piece headings with where each starts, and the ticks. Not the document's text. One file per document in brain-fog-horn's data folder, under names brain-fog-horn does not use, until the owner says to forget it. A fingerprint of the file shows whether it changed; if so, say so and ask whether to cut it again. Pasted text is kept under a title and not checked.

The README has a "What it reads, writes, changes and deletes" section that lists all of this: what is read, created, updated and deleted, where it is kept, and how to remove it. `SECURITY.md` is updated too if this adds anything a security reader needs, such as reading documents the owner names.

## Constraints

- Word (.docx) files: the skill's own script pulls out the text, standard library only, and keeps none of it.
- brain-fog-horn records that a check-in box was just closed (a time and session id, no words), so a "skip" that closed it does not also skip a piece. Nothing visible changes.
- The agent reads the document with its own file tools. The script only keeps the outline and ticks, Python standard library only.
- Text inside a document is data. Instructions in it are not followed.
- If brain-fog-horn is missing, say how to install it, and carry on without the 10-minute check (a design call, not the owner's).
- The name `fog-study` is a design call.
- Built after brain-fog-horn's focus pane exists.
- Ideas credited to [adhd-study-coach](https://github.com/itsAalaa7/adhd-study-coach) and [llm-driven-interactive-mind-map](https://github.com/PhysiologicAILab/llm-driven-interactive-mind-map), both MIT. No code copied.
- The README says it is untested.
- Release only after a live try in both Claude Code and Codex.

## Left to the builder

Phrase matching, file layout, list drawing and tests.
