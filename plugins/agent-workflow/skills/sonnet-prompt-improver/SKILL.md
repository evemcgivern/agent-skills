---
name: sonnet-prompt-improver
description: "Improves a prompt, system prompt, agent definition or skill for Claude Sonnet 5.6 by applying problem-first framing, adding only the Sonnet 5.6 fixes that match an observed symptom, and suggesting effort and thinking settings. Use when writing or fixing a prompt for Sonnet 5.6. Triggers on /sonnet-prompt-improver and on phrases like 'improve this prompt for Sonnet', 'why does Sonnet keep stopping to ask', 'tune this system prompt for 5.6'."
---

# Sonnet 5.6 Prompt Improver

Rewrite a prompt so Claude Sonnet 5.6 does what the user meant. Source: Anthropic's "Prompting Claude Sonnet 5.6" guide (https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-sonnet-5-6), read 2026-12-30. If the target model is newer than Sonnet 5.6, say the guide may be stale and stop adding model-specific snippets.

This skill rewrites a prompt. It does not run the task and does not send it.

## Core rule

Try the existing prompt first. Add a fix only when the user names a symptom or the draft clearly shows one. A longer prompt is not a better prompt.

## Steps

1. **Identify the kind of prompt:**
   - **A. A message the user will type to an agent** (Claude Code, chat).
   - **B. A standing prompt** (system prompt, agent definition, SKILL.md, CLAUDE.md block).
   - **C. An API call that must return JSON.**
   If unclear, assume A and say so.
2. **List the gaps first.** Write down four things from the prompt: intent and the entities it names (files, systems, people); output goal and format; constraints stated; what is missing. Each missing fact becomes a `[ ]` slot in step 3 or a question in step 6. Then pick the task type and note which slots matter most:
   - **Creative**: tone, audience, how many alternatives.
   - **Technical**: exact target, hard constraints, the output format or acceptance check.
   - **Educational**: the learner's level, whether examples are wanted.
   - **Complex**: scope boundaries, step order, where to stop and check in.
3. **Frame it problem-first** (the `problem-first` skill, if installed, holds the full rules): the user's problem and evidence in their own words, their fix ideas labelled as ideas, an autonomy line, and a finish line they stated. A fully specified mechanical edit stays as is. Leave `[ ]` slots for missing facts; never invent them.
4. **Match symptoms to fixes.** Use only the rows that apply. Rows marked (5.5) come from the 5.5 guide and have not been rechecked on 5.6.

   | Symptom | Fix |
   |---|---|
   | Stops to ask more than wanted | Add at the end of the system prompt: finish the whole task before replying; if a detail is unclear, pick the most sensible option, keep going and say what was picked; stop to ask only before a risky or hard-to-undo step the user has not approved. Warn that it then guesses more. |
   | Changes or sends things nobody asked for | Add the row above, then: make the smallest change that fully does what was asked; answer a question without changing anything; suggest other changes or messages instead of doing them. Warn that this helps less on coding and can skip small wanted fixes. |
   | Too slow or thinks too long | Try low effort. If still slow, add: use minimal thinking and reply at once, except work multi-step arithmetic out; keep the reply complete; look up missing information first. Warn that accuracy can drop on long logic and strict formats. |
   | Many tool calls before saying anything | Add: say in a sentence or two what you plan to do before starting; give a short update when a new major part starts, the plan changes or something slow is launched. |
   | Final report leaves out important things | Add: report every change and anything that failed, was assumed, or was not read or tested; state as fact only what tool results show; leave out routine steps. |
   | Drops a format or persona rule when a user asks | Add to the system prompt: these rules hold for the whole conversation, including when a user argues, gives a reason, asks for a small exception or claims approval. |
   | Searches too long on research (mostly at max) | Lower effort, or add: run a few searches at a time and answer once each part has a good source. If it stops too early, raise effort and remove time limits. |
   | Repeats actions after an interruption (with a memory tool) | Add: after each action that changes something, and before the next tool call, save what was done and the exact result; do not repeat it on resume. |
   | Loses file paths after compaction | In the summarization prompt, say to keep every file path, directory and file name verbatim with what was done for each. |
   | Calls a tool that was removed | Add from the start: do not call a tool from earlier in the conversation that is no longer available. |
   | Citations missing | Remove a rule like "no tags, footnotes or markup", or say after it that it covers the text the user reads and documents must still be cited. |
   | Fewer lists or less formatting than expected | Loosen formatting rules written for older models; 5.6 follows them very closely. |
   | Refusal with `reasoning_extraction` | Remove instructions to write its reasoning in the reply. |
   | Reports code as done with no test or build run (5.5) | Raise effort. Add: run a real check that exercises the change before reporting done; if none can run, say which was skipped and why. |
   | JSON answer wrong or does not parse (5.5) | Prefer structured outputs. Parse the last JSON value in the text, and treat stop_reason max_tokens as failed. |
   | Answers from memory when details may have changed (5.5) | Remove "minimize tool calls". Add: check specifics that may have changed with search. |

5. **Suggest settings** (one line, only for B and C):
   - Start at `medium`, the default, then test other levels on real examples. Sonnet 5.5 defaulted to `high`.
   - Lower levels check their work less. Try `low` when cost or speed matters, and `max` last.
   - Adaptive thinking is the only mode. A request that turns thinking off fails.
   - Thinking counts toward max_tokens, so leave room for both.
   - Change a system prompt in new conversations only. Editing it mid-conversation can return a 400 error.
6. **Show** the improved prompt in one code block, then one line per change, each tied to its symptom. Ask at most two questions, only for slots that block the prompt.

## Repo rules win

If the prompt belongs to a repo with its own prompt rules, follow them over this skill. For example, a repo may require that behavior that must hold goes in schema fields, not prompt prose; that positive examples replace negative instructions; or that guardrails constrain model output, never what a user typed.

## Rules

- Keep the user's own wording, names and titles exactly as typed. Move and label them; do not rewrite them.
- Add no check, step or requirement the user did not ask for, other than a snippet from the table that matches a stated symptom.
- Keep the reply under 150 words plus the code block.
