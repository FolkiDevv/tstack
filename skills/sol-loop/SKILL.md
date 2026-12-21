---
name: sol-loop
description: Use when the user says "sol loop".
---

# sol-loop

Have a second model review your code in a loop before (or after) opening a PR.

Verify findings before making any change. Push back on scope
creep. If the PR size starts to grow meaningfully from review changes, stop
immediately.

## Reviewer

Use OpenAI's latest GPT Sol model (via `delegate_task` with `role: "review"` in
T3 Code, or a native Sol subagent outside T3), unless the user names another
model. One reviewer at a time; it must not start subagents.

## Shared budget

Read the [shared review policy](../review/references/policy.md). Include its scoring brief in
every delegation. Share its ledger and two-pass limit with all other
reviewers and PR follow-ups. No reviewer may start another reviewer.

## 1. Scope

Check `git status --short` and keep unrelated changes out of scope (stop and
ask if they overlap). Find the base commit (`git merge-base HEAD
origin/<base-branch>` after `git fetch origin`, or `HEAD` for uncommitted work
only). Run the relevant checks before sending for review.

## 2. Review brief

Send this brief with the shared scoring rubric in round 1:

```
Review only. Do not edit, commit, push, comment on PRs, or start subagents.
Repo: <abs path>
Base: <sha> (diff with `git diff <base> [-- <paths>]`, plus untracked files in `git status --short`)
Intent: <1-2 sentences>
Out of scope: <scope>
Checks: <results; note missing or pre-failing>

Read surrounding code. Find real bugs, broken callers, or mismatches with intent.
Skip style unless it hides a bug. Favor the smallest change.
Use the attached scoring rubric. Only report new or worsened failures.
Return each ID with path:line, impact N/10, confidence N/10, trigger,
expected vs actual behavior, evidence and a targeted check. Group by cause.
End with VERDICT APPROVE or BLOCK and a final line containing only END.
```

## 3. Decide and recheck

Apply the shared policy to every candidate. Check the trigger, code and
counterevidence yourself. Record both scores and why each ID is fixed,
refuted, deferred or blocked. Batch only verified blocking fixes. Run
targeted checks and compare production diff size to the original.

If behavior changed and a pass remains, send a fresh reviewer the initial
brief, ledger and delta. Limit the recheck to affected behavior and open IDs.
Stop after pass two. Report incomplete coverage, an unresolved serious risk
or a remaining blocker to the user with the exact evidence needed. Never
claim a reviewer approved if its actual verdict differs.

Do not push during the loop. Push after approval only if asked. When pushing to
a PR, add above the model blurb:

`Reviewed with sol-loop: <N> rounds with <model display name>. Verdict: approved.`

Summarize: rounds, model used, diff size before/after, what changed, declined
findings, and whether you pushed.
