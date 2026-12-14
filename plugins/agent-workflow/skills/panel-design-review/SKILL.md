---
name: panel-design-review
description: "Reviews a design before it is built, while the human decides: a facts check against the real system, one design agent, an attack by the strongest reviewer, one batched set of questions, a spot-check, and filing only when authorised. A full panel of specialist agents runs only when asked for, and uses many more tokens. Use on /panel-design-review and on phrases like 'review this design with a panel', 'run a design review with agents', 'put this design through a panel', 'stress-test this design with subagents'."
---

# Panel design review

Status: one real run of the full panel. The lean size, the default, has not been run as written. Log time and tokens in every run.

You are the main session. You run subagents over one design. The human
decides every product question. Agents advise, check and draft. Treat every agent
report as a lead, not a fact.

## Help

When invoked with `help` or `--help`, read [the help page](references/help.md),
show it, then stop. Do not start a run, start agents or write files.

## Two sizes

**Lean (default).** One design agent and one adversarial reviewer. No lead agent, no teams, no code map and no merge agent. The design agent answers the findings and writes the final design.

**Full panel (only when the human asks for it).** A lead agent, specialist agents, a code map and a merge agent. In one test it used about five times the tokens of one design agent with one review, and two judges rated the designs about level. Say this before you start it.

Every step below applies to both sizes unless it says "full panel".

## When not to use it

- The change is small, easy to undo and needs no product decision. Do it, with your normal review.
- The human wants a quick opinion. Answer it.
- There is no real system to check the design against and no one to decide. The ground and decide steps then have nothing to do.

## Files

Keep every handoff in a file, not in chat. Make one working folder for the run and put these in it:

- `brief.md`: the one-page brief.
- `facts.md`: the checked facts.
- `drafts/`: one draft per team.
- `findings/`: the reviewer's findings, and each team's replies.
- `decisions.md`: open questions and the human's answers.
- `final/`: the merged design.

## Steps

0. **Understand the real problem.** Use the problem-first skill where available. Write a short problem statement at the top of `brief.md`, using [references/problem-statement.md](references/problem-statement.md). The human confirms it before any agent runs. If the stated request and the real problem differ, say so and ask once.

1. **Classify the problem.** Name the design type, or several, in `brief.md` and `facts.md`, from the confirmed problem statement. The type sets what the ground step checks and, in a full panel, who is on it (see "Who and when to hand off").

2. **Frame.** The human states the goal. Write `brief.md` on one page: goal, who it is for, scope, what is out of scope, what already exists. List what is missing. Ask the human for all of it ONCE, as one batched set of questions. Use the host's question tool if it has one, with a recommended option first.

   When the design takes away or limits access, data or files, ask now what people keep of what they already have. A simple answer here can remove a large part of the design.

3. **Ground.** Before any design agent runs, check the brief's facts against the real system. When the design touches a database, use the db-truth skill where available: dump the real schema of every table the design names, label every relationship as one-to-many, many-to-many or single-valued, and check access rules, grants, and function settings. Read the database schema and row counts with read-only queries. Find code call sites and cite each as `file:line`. Write `facts.md`. Mark every claim as checked (with the command or `file:line`) or unverified. Never write to a production system. Name the live facts this design cannot stand without (see [references/panels.md](references/panels.md), last column) and mark each as `required` in `facts.md`. If a required live check is denied, times out or cannot run, pause the relay. Tell the human. Then either get the fact or narrow the design so it no longer depends on it. A required fact that is still unverified blocks filing and blocks the merge from calling the design ready. If the live system contradicts the brief, stop. Show the human both versions and ask which holds.

   Full panel: add a **code map** to `facts.md`: one cheap agent traces the code once. Each entry has the claim, the `file:line` and the few lines themselves. This keeps the authors from each tracing the same code.

4. **Design.** Send the brief and `facts.md` to one design agent.

   In the lean size, pick that agent by design type:
   - mostly a screen or user flow: a UX designer;
   - data, API, security or more than one system: an architect, told to cover the screens too.

   For a design that is both and hard, offer the full panel.

   Full panel: relay to the domain and design agents through one lead design agent. Tell them to start from the code map and open code only for what it does not cover. When an author finds a gap or an error in the map, fix `facts.md`. A typical panel is a domain expert, a content or story agent, a specialist for the subject, then UX, accessibility and creativity agents. Each agent gets:
   - the file paths to read, not pasted text;
   - the deliverable, stated first;
   - what it must not do: read-only, no filing, no edits outside its draft;
   - a length cap;
   - a stop condition: if the code contradicts the design, quote both and stop.

5. **Attack early.** Give the FIRST drafts to the strongest available model as an adversarial reviewer. It gets `facts.md`, the drafts and the code paths. Tell it to break the design, not polish it. Do NOT pass the authors' conclusions or verdicts. The reviewer reads the code itself and does not rely on the code map: one wrong or missing line there misleads every author the same way. It is read-only and has a word cap. Expect blockers, serious findings and contradictions between design and code.

   **Review limit: two rounds.** A round is one attack and the fixes for it. If the second round still finds blockers, stop. Give the human the findings and at least one simpler design that removes the failing part. Do not start a third round unless the human asks. Reviews in steps 8 and 10 count as rounds. When the limit stops you, say what was not reviewed, and ask before filing.

6. **Hand back.** Give the design agent the findings (full panel: give each team only its share). Ask it to confirm, correct or reject every finding, with evidence. A rejection with no evidence stands as a finding.

7. **Decide once.** Collect every open question into ONE `decisions.md` and ONE batched question set for the human. Give each question options and a recommended one. If the human says a question needs more evidence, such as a rule of play or a bit of research, send it to the right agent, then return to the human. Record every answer in `decisions.md`.

8. **Finish the design.** Finish only a design that has been reviewed in its final form. If the review limit stops you, the human chooses, and the design says what was not reviewed. In order:
   1. Reconcile the decisions against `brief.md` and `facts.md`, and update `brief.md` from the human's decisions.
   2. If a decision changes the scope or adds a dependency, reclassify the design (step 1) and recompute the skips and the `required` facts.
   3. Compare the revised brief with the evidence already in `facts.md`. Go back to step 3 for each new or changed dependency, and recheck every fact whose assumptions changed, even when the dependency stays the same (for example a new user role on the same API). Verify every newly required fact. Do not refresh drafts until these checks pass.
   4. Have the affected author refresh the draft from the decisions. Then run the reviews the new types call for on the refreshed drafts, including the step 5 attack for data, billing, auth, security or multi-system designs. The reviewer gets the updated drafts and the checked facts. Review the interaction between old and new parts, not only the new part.
   5. Send any new product question back to the human (step 7) and restart at substep 1 for the answer, so the brief is updated before anything is reclassified or grounded.
   6. Resolve new blockers. Only then does the design agent write the final design (full panel: one merge agent merges the reviewed drafts), using `decisions.md` to resolve open choices and keeping every safeguard the drafts already settle. Compare the merged design with the approved drafts. Send any substantive divergence back through the applicable review before step 10. Each part of the merged design has a "Not verified" section.

9. **Draw the architecture.** When the design has components that talk to each other, draw one architecture diagram from the merged design and `facts.md`. Follow [references/architecture-diagram.md](references/architecture-diagram.md). Use the diagram-design skill if it is available. If it is not, write a Mermaid diagram. Never depend on either tool: the same rules apply to both. Put the diagram in every issue or document that the design produces.

10. **Spot-check.** Re-read ONLY the one or two claims the whole design rests on, such as a cited `file:line` or a count. Run it for every design that depends on a load-bearing claim, including internal changes, even when nothing is filed. Correct anything an agent got wrong. If a correction is material, meaning the design relied on the claim, do not file: update `facts.md`, send any product choice to the human, restart step 8 at substep 1, and redraw the diagram (step 9) from the reviewed revision. A material correction invalidates every draft that relied on the corrected fact, and its approval, even when `decisions.md` is unchanged. Refresh and review those drafts again within the review limit (step 5), and pass this step on the revised design before filing. Say what you checked and what you did not.

11. **File.** Only when the human has authorised filing, file the issues. Link children to the parent. Open each filed issue and check it says what you meant.

## Who and when to hand off

The panel depends on the problem type. See [references/panels.md](references/panels.md) for one row per type: agents to include, agents to skip, the stage with the most weight, and what the ground step checks. The types are: user-facing flow or screen, data model or schema, API or integration, AI content or generation, billing or auth or security or multi-system, and spatial or visual content. A design can be several types. In a full panel, merge the panels.

Triggers:

- Ground and design: always.
- Attack: always for data, billing, auth, security or more than one system. Other designs may use a mid-tier reviewer.
- Hand back: whenever the reviewer returns findings for that team.
- Merge agent: full panel only, when there is more than one draft.

Skips (agent skips apply to the full panel). The main session records each skip and its reason in `facts.md`. Examples: no spatial content means no cartographer. No database means db-truth and database queries do not run. Every other check for the design's types in `references/panels.md` still runs, such as provider settings, contracts and live configuration. Record any required evidence you could not get in `facts.md`. No outward-facing change means step 11 (File) does not run.

Stop rule: hand back to the human whenever two agents disagree on a product question, or the live system contradicts the brief. Never pick a side for them.

Pick the cheapest model that fits each job. Escalate a stage after two failed attempts.

## Host tools

**Claude Code.** Start each agent with the `Agent` tool and name its `model`. Give agents read-only tools where the host allows it. Follow up with `SendMessage`. Ask the human with `AskUserQuestion`, recommended option first. Use `isolation: "worktree"` only for an agent that must write.

**Codex.** Do not look for `Agent`, `SendMessage` or `AskUserQuestion`. Ask for each subagent in plain words ("spawn an agent to read these files and return a table"), or use a custom agent if your setup defines one. Pick a model and effort in the request, and report it if the host cannot. Subagents inherit the parent's sandbox: run them read-only, except that each may write its own file in the run folder. If the host cannot allow that, the main session saves the agent's reply to the file. Ask the human in a short numbered list, recommended option first. Codex may hold its reply until the agents finish. If it does, say so once and keep each batch small.

**Any host.** The brief, facts, findings and decisions are files, so they work the same everywhere. If no subagents exist, run the steps one after another in separate passes and say that the attack step is then a self-review, not an independent one.

## Model routing

Use `efficient-frontier-routing` (in this plugin) to pick models.

- Stronger model: the design agent, the adversarial reviewer and, in a full panel, the lead and merge agents.
- Cheaper models: fact scans, counts and web research.
- Small tasks stay in the main session. A brief costs more than a quick read.

Name the model each agent should use and check which one ran.

## Rules that hold

- The human decides product questions and authorises anything outward-facing, including filing, posting and sending.
- Agents are read-only unless the brief says otherwise.
- Briefs are files, not chat.
- A reviewer gets evidence, not verdicts.
- Verify the one load-bearing claim yourself.
- An agent that finds the design solves a different problem than the stated one stops and reports to the human.
- A contradiction becomes an open question or issue. Never smooth it over.
- Say what was not checked. Do not claim a result nobody ran.

## What went wrong when this was run by hand

Three honest lessons from a manual run of this flow:

1. An agent's note about what the code saved was wrong. A later agent caught it. Check any "the code does X" claim against the code.
2. An agent's count of affected rows was wrong. It said 9. The real number was 1. A database check fixed it. Count with a query, not with a report.
3. The first diagram could not be visually checked. The draft said "not visually reviewed" instead of claiming it looked right. Say that when you cannot look.

## What the first real run showed

One change to an existing feature, run as a full panel and again as one design agent with one review:

- Two judges averaged the panel design 80 and the single-agent design 85 out of 100. The difference was inside the tie margin set beforehand. Each judge preferred whichever design it read first, so swap the order when you compare designs.
- The panel used about 4.1 million subagent tokens. The single agent used about 0.75 million.
- Each size found something that the other missed.
- Most rounds went into one cleanup feature. One question, "what do people keep?", removed that part.

This is one run. It does not show which size is better for other designs.

## Report

End the run with: the files made, the diagram and how it was checked, the decisions the human took, what was checked and what was not, and the time and tokens used. Each log is evidence for or against the skill.
