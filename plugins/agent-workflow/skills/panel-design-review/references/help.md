# Panel design review: help

## What it does

It reviews one design with subagents before you build it. You decide every product question. By default one agent drafts and one reviewer attacks. A full panel of specialists runs only if you ask.

## Start a run

```text
/agent-workflow:panel-design-review
Review this design with a panel: <goal in one line>
```

In Codex, ask for `panel-design-review` by name. You can also say "run a design review with agents".

## Use cases and prompts

Start each prompt with `/agent-workflow:panel-design-review`, then add one of these.

| Use case | Prompt |
|---|---|
| A new screen or flow | "Review this design: a guided setup flow for new users. It replaces three separate pages." |
| A schema change | "Review this design: let one record belong to many projects. Check the real tables first." |
| A new integration | "Review this design: send order events to a partner webhook, with retries. Do not file anything." |
| An AI feature | "Review this design: generate a weekly summary with a model. I care about cost per run and bad output." |
| Billing or permissions | "Review this design: add a read-only role to shared workspaces. Attack it hard before I decide." |

For a design that already exists, say "review the design in <file or issue>".

## What happens

1. You confirm a short statement of the real problem.
2. You answer one batch of questions, including what people keep if access or data is taken away.
3. The session checks the facts against the real system, read-only.
4. A design agent writes the first draft: a UX designer for screens, an architect for data, API or security. Full panel: several agents draft from a shared code map.
5. A reviewer on the strongest model reads the code itself and tries to break the draft.
6. The authors answer the findings. There are at most two review rounds unless you ask for more.
7. You answer the open questions in one batch.
8. The final design is written. Full panel: one merge agent merges the drafts.
9. The session draws the architecture diagram.
10. The session re-checks the claim the design rests on.
11. Issues are filed only if you say so.

## What you do

- Confirm the problem.
- Answer two batches of questions. A scope change can add one more.
- Say whether to file.

## Controls

Say these in plain words with your request.

| You want | Say |
|---|---|
| The large size | "use the full panel" |
| Cheaper or stronger models | "use a cheaper model for fact scans" |
| Fewer agents | "skip the creativity agent" |
| No issues filed | "do not file anything" |
| Another work folder | "put the run files in <folder>" |

## Good to know

- The full panel uses a lot of tokens: about 4.1 million in one test, against 0.75 million for one agent with one review.
- Use the full panel for difficult design decisions that need careful implementation.
- The lean size has not been run as written. Ask for time and tokens in the report.
- The facts check needs read-only access to the real system.
- A small change that is easy to undo does not need this.
