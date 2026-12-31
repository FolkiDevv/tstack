# Scored review

Use `FolkiDevv/tstack/review@<full commit SHA>` in a trusted default-branch
`workflow_run` after pull request CI. The action expects a single owner-authored,
same-repository PR targeting the default branch, or a [release PR](#release-prs).
The triggering workflow must be `.github/workflows/ci.yml`. The farm also requires `secrets.yml`.
Supply the job's `GITHUB_TOKEN` and the environment secrets `ANTHROPIC_KEY`
and `REVIEW_FINDINGS_TOKEN` only to the pinned review step.
Give Actions read access to actions and contents, write access to issues, pull
requests and statuses, and permission to approve reviews. Limit the environment
to the trusted default branch. Keep stale approval dismissal enabled where
available. No checkout step is needed. The bare Git fetch reads both revisions
without running project code.

For a new repository, set trusted job variables `REVIEW_BASE`, `REVIEW_PROTECTED`
(space-separated lowercase glob patterns) and `REVIEW_NOTES`. The common
protected patterns always apply. PR content cannot supply these settings.
The service sends the diff, changed paths, title and up to 4,000 characters
of description to Anthropic. Keep secrets out of PRs. Review is limited to
320,000 bytes including context. Unsupported changes need manual review.
The model is Opus 5.5. A second independent request checks proposed blockers.
Each request allows up to 24,576 output tokens for thinking and the JSON
response together. A truncated response blocks approval even if its JSON
parses. The action has no agent tools.

## Release PRs

When the default branch is not `main`, a PR from it into `main` is a release.
Its changes already went through their own PRs, so the action checks where they
came from and sends nothing to the model. It approves when:

- CI passed on the current head;
- every commit on the default branch since the last release is the merge of
  its own PR into that branch;
- `main` has no content that the default branch lacks.

Size, binary and protected-path limits do not apply. A direct push or a hotfix
that was not merged back blocks the release. A PR into `main` from any other
branch still needs manual review.

## Private reports

Create a fine-grained GitHub token restricted to the private
`FolkiDevv/review-findings` repository with Issues read/write and the
default Metadata read permission. Store it as `REVIEW_FINDINGS_TOKEN`
in each project's branch-restricted `pr-review` environment. Rotate it
there before expiry. Everyone with read access to the report repository
can see findings from all projects. Keep it private and owner-only.

When a review contains sensitive findings, the action checks the destination's
identity and visibility, then creates one private issue for that run before
approval. The PR links each numbered finding to the issue. Only its disposition
and scores are shown publicly. The issue contains the source PR number, commit
IDs and the location, trigger, consequence and evidence for each private item.
No full diff or model transcript is attached. Reruns can produce new reports.
If delivery fails, approval stops. Check the environment secret, token expiry,
Issues permission and destination visibility, then rerun the trusted review.
Never paste private findings into a public reply or CI log.

## Decisions

Use the [shared scoring policy](../skills/review/references/policy.md).
One editable summary reports the scores. Low-impact noise is suppressed.
The `Scored review` commit status and GitHub approval refer to the current
head. Check both and the repository's merge requirements. A failed gate
gives a specific reason. For counterevidence, update the PR description and
rerun the trusted review on the same head. A rerun withdraws this bot's
earlier approval. Protected changes need an independent human decision through
the project's existing manual review process. This action never merges or
changes branch protection. Never automate a bypass.

The agent's two-pass limit controls edits. Every new head still needs a
complete CI and policy evaluation. To roll back, revert the caller workflow
or restore the previous trusted pin. Re-run CI on open changes.
Run `python3 -B -m unittest discover -s review` from the repository root.
Refresh existing global skills with `python3 scripts/install-review-skills.py
~/.codex/skills ~/.claude/skills` and repeat with `--check`.
