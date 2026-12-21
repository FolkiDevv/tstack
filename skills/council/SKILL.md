---
name: council
description: Trigger this if the user says 'council'.
---

# Council

Before auditing, address outstanding PR comments, fix known issues, and run
checks (skip fixes to code being replaced).

Run three read-only delegates in parallel (one flagship model from each of
three different providers at high reasoning effort, such as Claude Opus, GPT
Sol, and Gemini Pro, or whichever models the user names).

Read the [shared review policy](../review/references/policy.md). Include its scoring brief in
all three requests. Require impact and confidence on each finding. Preserve
each delegate’s separate overall PR score for comparison and any explicit
`council N` goal. Never use an average to waive a blocker.

## Running rounds

Verify candidates independently. Wait for all delegates before editing.
Use one ledger, batch verified blockers, then recheck affected behavior once.
If a requested overall score is still unmet, report the gap. Never change
code solely to chase points or restart the budget.

## Reporting

Report all results in the thread. If a PR is open, edit the PR description (do
not post a comment) to place this table before the final attribution line:

```markdown
## Council review

Rounds: 2

| Delegate | Round 1 | Round 2 |
| --- | --- | --- |
| Claude Opus | 7/10 | 9/10 |
| GPT Sol | 8/10 | 10/10 |
| Gemini Pro | 7/10 | 9/10 |
```

Write `no score` if a delegate omits one; never invent a score.
