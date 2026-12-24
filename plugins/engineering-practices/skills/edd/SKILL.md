---
name: edd
description: "Experiment-driven development for any project. Run an experiment, analyze it, fix, verify, and baseline, with guardrail metrics and sample sizes fixed before the run. Use --auto for an unattended keep-or-discard loop that changes one file at a time. Use when tuning a prompt, config, scoring rule or model choice against a measurable number, or when asked for 'EDD', 'experiment', 'autoresearch' or 'optimize against a metric'."
---

# EDD: experiment-driven development

General method. Works in any project that has a command which prints a number.

The loop: **Run, analyze, fix, verify, baseline.**
`--auto` adds a loop that keeps or discards each change by itself.

## Project overlay

Before anything else, look in the repo for project-specific experiment skills or docs
(`.claude/skills/experiment*`, `docs/**/experiment*`, `AGENTS.md`). They name the
commands, content types, metrics, guardrails and baseline locations. Use them.
If there is none, ask for: the command, the metric, the change surface and the guardrails.

Never write baselines or ledgers outside the repo being tested.

## Principles (always apply)

1. **Offline is a proxy.** A high offline score is necessary, not sufficient. When
   users disagree with the metric, trust the users and change the metric.
2. **Every metric traces to a user outcome.** Ask: what user behavior changes if this
   number improves? If none, drop it.
3. **Guardrails are floors.** Name them before the run (legal, safety, cost, latency,
   accuracy). A change that improves the target and degrades a guardrail is rejected.
   Report `GUARDRAIL REGRESSION` whatever the overall score.
4. **Test the real entry point.** Call the code path production calls, not the model
   or function underneath it. Direct calls skip validation, limits, retries and cost
   logging, so their scores are not valid baselines.

## Statistical rules

- **Fix N before looking at results.** Never stop early because it "looks good enough".
- **Fix N from a pilot.** Take the score SD from a pilot or the last run, then choose N
  for the smallest change you need to see. Two-sided 0.05, 80% power, unpaired:

  | Pilot SD | Smallest change to detect | N per arm |
  |---|---|---|
  | 0.4 | 0.3 | 28 |
  | 0.4 | 0.2 | 63 |

  Samples from one fixture are not independent: analyze by fixture. Never pair
  same-index samples at temperature above 0 unless both arms share a seed.
- **A single run is an anecdote.** Baselines need 3 runs or more. Report mean AND SD.
  A coefficient of variation above 10% needs investigation before baselining.
- **No p-hacking.** Do not re-run until you like the score. If a result surprises you,
  find the cause.
- **Many comparisons:** with N things tested at once, divide the threshold by N (Bonferroni).
- **"No worse" needs a margin stated up front** (for example "overall may drop by at
  most 0.2"). Report whether the confidence interval stays inside it. Never write
  "SAME" or "no effect". Write "cannot rule out a drop larger than X".
- **Rule of three:** 0 bad outputs in N bounds the true rate below about 3/N at 95%.
  0 of 30 means under about 10%, not "never". Under 1% takes about 300 clean samples.
- **Head-to-head judging runs in both orders.** Judge A/B and B/A, count only verdicts
  that agree, and report the position-bias rate. A single-order win can be pure slot bias.
- **Check the judge can tell scores apart.** Flag any rubric dimension where the judge
  used 2 or fewer distinct scores. Add 5-10 human-scored items to calibrate. Use a
  judge from a different model family than the generator.
- **Seeded shuffle, saved prompts.** Use a seeded Fisher-Yates shuffle, not
  `sort(() => Math.random() - 0.5)`. Save the judge prompts and the seed with the results.

## Manual mode

1. **Run** the project's experiment command. Find the newest results file.
2. **Analyze.** Show: overall score vs baseline, success rate, cost, per-metric breakdown,
   a guardrail block (always), and mean ± SD when N is 3 or more.
3. **Root cause.** Group issues: product code bug, test or checker bug, configuration,
   prompt. Rank by impact. Map each to a fix.
4. **Fix** only after the user picks which. Commit each fix. Re-run. Show before and after.
5. **Baseline** only after 3 runs or more, guardrails not regressed, CV under 10%.
   Log date, score, SD, N, commit and average cost. Flag a cost rise above 20%.
   A change that doubles cost needs explicit approval.

## `--auto`: unattended keep-or-discard loop

Use only when ALL of these hold. If one fails, use manual mode.

| Needed | Why |
|---|---|
| One file (the **change surface**) the loop may edit | Limits damage and keeps diffs reviewable |
| A command that prints one number | Defines "better" |
| Guardrail commands with floors | Stops gaming the target |
| A tuning set and a **held-out set** | Stops overfitting to the loop's own score |
| A spend cap the user approved | Paid calls cost real money |

Not suitable: metrics that need live audience traffic (emails, ads, landing pages). The
loop can draft variants there, but only a real A/B test can score them. Do not run it
unattended.

### Setup gate (stop and ask if any item is missing)

1. State the change surface, metric (and direction), guardrails (with floors), tuning
   set, held-out set, and the command for each.
2. **Validate the metric before the pilot.** Run the checker on 3 real outputs you can
   judge by eye. A good-looking output that scores low means the checker is stale (it
   reads fields or rules that no longer exist): **offer to repair it** (see "Scorer
   audit and repair"). Do not run the loop on a stale scorer. Then run the pilot. If the baseline mean is within 5% of the maximum, the metric is
   saturated and cannot show a gain: add checks for rules the target itself states, or
   stop. Once the loop starts, the checker is frozen and the loop may not edit it.
   A checker the same agent wrote is a risk (the loop can learn to please the checker,
   not the user): have the user skim its rules, and have a reviewer from another model
   family read it. Score only what the target's own instructions require. Do not
   invent taste.
3. **Pilot.** Run the baseline at least 3 times. Record mean and SD. Choose N per round
   and the minimum change worth keeping (at least the smallest detectable change, never
   below 2 standard errors of the baseline mean). If the SD is too large to see that
   change at an affordable N, stop: the metric is too noisy.
4. **Budget.** Set max rounds, max cost per round and max total cost. **Ask the user to
   approve the total before the first paid call.** Stop the loop at the cap, no extension.
5. Create a new branch (or worktree) for the loop. Require a clean working tree.
   The loop never touches `main`, `dev` or another branch.
6. Create the ledger (see below). Hold-out scores stay out of the proposer's context.

### Each round

1. Write one hypothesis in one sentence into the ledger **before** running.
2. Change only the change surface. One idea per round.
3. Run the tuning set (N per arm) and every guardrail command.
4. **Keep** only if the improvement is at least the minimum change AND no guardrail
   dropped. Then commit with a conventional message that names the hypothesis.
5. Otherwise **discard**: `git checkout -- <change surface>`. Never `git reset --hard`.
6. Log the round: hypothesis, tuning mean ± SD, delta, guardrails, kept or discarded, cost, commit.
7. A discarded hypothesis is never retried unchanged. No re-rolls.

### Stop when

- Budget (rounds or money) is reached.
- 5 rounds in a row are discarded.
- A guardrail fails twice.
- The baseline score drifts by more than 2 SD with no change (the eval or the model moved).
- Anything unexpected: an error, a dirty tree, a file other than the surface changed.

### Finish

1. Run the held-out set **once**, original vs final, in both orders if a judge compares them.
2. **Offer an agent review.** A score only checks what the target states. If the project
   has an agent whose job fits the content (a domain expert for that kind of output),
   offer a blind review by it. The user decides whether to run it. If the project overlay
   requires a review, run it, and treat a rejection as a discard. If no review ran, say so
   in the report. Never name a project's agent in this skill: the overlay does that.
   Use `scripts/blind-pairs.mjs` in this skill's folder (plain Node, no install; run
   `selftest` first if unsure):
   - `arms --surface <file> --base <rev> --cmd "<command>" --out <dir>` runs the project's
     output command on the changed and the original version of the change surface. The
     command reads env `OUT` and writes `{ "<scenario id>": <output> }` there. It needs a
     committed change surface and restores it afterwards.
   - `pairs --original <dir>/original.json --final <dir>/final.json --out <dir> --request
     <text or file> [--fields a,b] [--seed N]` writes `review-pairs.md` for the reviewer
     (A and B in random order, no scores, no arm names) and a private `key.json`. Give the
     reviewer only `review-pairs.md`.
   - `score --key <dir>/key.json --verdicts <file>` reads the reviewer's one-line verdicts
     and prints KEEP, DISCARD or UNVERIFIED. A hard error (wrong rule, fact, number or
     total) in the changed version discards it. A slip (prose that contradicts its own
     data) does not discard it, but the report must list every slip.
3. Report: tuning gain, held-out gain, guardrail table, rounds kept and discarded, total
   cost, and the ledger path. If the held-out gain is much smaller than the tuning gain,
   say the loop overfit.
4. Leave the branch unmerged. The user reviews the diff. Never push, open a PR, merge or
   deploy from the loop without a separate request.

### Ledger

One row per round in `edd-ledger.tsv` inside the experiment's results folder:
`round  hypothesis  tuning_mean  tuning_sd  delta  guardrails  decision  cost_usd  commit`

## Scorer audit and repair (`--audit`)

Stale scores are worse than no scores: they pass or fail work for the wrong reason.
Use `--audit` on its own, or whenever the setup gate finds a stale or saturated scorer.

1. **Detect.** Grep is not enough: a field read can look fine and still be dead. Read the
   generator's real return type next to each field the scorer reads. (One trial: grep
   flagged 6 scorers that read the same field; only 1 was confirmed stale.) For each scorer, run it on 3 real outputs you can judge by eye. Flag it
   when a good output scores low, a field it reads does not exist in the output, it
   reads a schema the code no longer has, or the baseline sits within 5% of the maximum.
2. **File the findings that are not the scorer.** A generator that lacks a field, or a
   real flaw the checker exposed, is not the scorer's to fix. Ask the user once per
   project whether to file issues and how (one per finding, or one batch). Never file
   without that answer. Write the answer into the project overlay so the next audit
   does not ask again. Never put a security finding in a public tracker.
3. **Offer the repair.** Say what is stale, why, and what the fix would check. The
   user decides. Never repair silently.
4. **Repair in its own commit**, before any baseline or loop, never inside a loop round.
   Score only what the target's own instructions require. Do not invent taste.
5. **Prove the repair.** The 3 hand-checked outputs now score as a human would. A
   deliberately broken output scores low. The baseline has room to improve.
6. **Review it.** The user skims the rules. A reviewer from another model family reads
   the scorer and the evidence, not the author's summary.
7. **Re-baseline.** Old baselines and trend logs were made with the old scorer. Mark them
   superseded and start a new baseline with 3 runs or more. Never compare scores
   across scorer versions.
8. **Record** the scorer version (the commit) next to every baseline.

## Report format

Lead with the result. Say what was and was not proven, each item with its command.
"Proven": the command and output. "Not proven": the reason and what would prove it.
Never claim an improvement without mean, SD and N.

## Status of this skill

Written 2026-12-24 from a project experiment skill plus an unattended loop mode.
The loop mode has not been run end to end. Treat the first `--auto` run as a test of
the skill, and keep the spend cap low.
