---
name: root-cause-analysis
description: "Use when someone asks why a bug, bad output or incident happened, asks for root cause analysis, RCA, a postmortem of a defect, or to research and file a problem that was noticed. Also use when a suggested cause needs checking before it is filed. Not for a live outage, and not for fixing the bug."
---

# Root Cause Analysis

The deliverable is a filed write-up that a person can act on. Investigate and file. Do not fix unless asked.

A cause someone hands you is a claim. Test it against the evidence before you file it.

## Write-up

Fill every line. Where you could not find an answer, write "Not found" and say what would find it. An empty or missing line is not an answer.

```markdown
## Symptom
What was seen, where and when.

## Cause
Each thing that had to be true, with file:line or the record that shows it.
Mark each one PROVEN (reproduced or shown by data) or INFERRED (read from code).

## Ruled out
Causes you were given or first suspected, and the evidence against each.

## Would disprove this
One check that would show the cause is wrong.

## Why it was not caught
The test, review, check or alert that should have stopped it, and why it did not.
"There is no test for this" is an answer.

## Since when
The change that introduced it (commit, release or date).

## How far it reaches
Other code with the same pattern (name the files), and records already saved wrong (a count).

## Fix and guard
The smallest fix, and the check that stops this class of defect. Not applied.
```

## Before you file

1. Search the tracker for the same defect. Add to an open issue rather than opening a second one.
2. A security defect goes through the repository's private route (`SECURITY.md`), never a public issue.
3. In a public tracker, leave out customer data and names.

Two defects noticed together get one write-up each unless they share a cause.

## Related skills

Use `service-debugging`, if installed, to rank causes of a live production symptom. During an outage, restore service first.
