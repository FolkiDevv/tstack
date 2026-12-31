import os
import unittest
from unittest.mock import patch

import gate

REPO = "FolkiDevv/Crown"
HEAD, BASE, PIN = "a" * 40, "b" * 40, "c" * 40
PR = {"user": {"login": "FolkiDevv"}, "state": "open", "draft": False,
      "number": 7, "head": {"repo": {"full_name": REPO}, "sha": HEAD, "ref": "feature"},
      "base": {"repo": {"full_name": REPO}, "sha": BASE, "ref": "develop"},
      "title": "Handle cancellation", "body": ""}
RUN = {"path": ".github/workflows/ci.yml", "head_sha": HEAD, "head_repository": PR["head"]["repo"],
       "pull_requests": [PR], "event": "pull_request", "actor": PR["user"],
       "id": 13, "run_attempt": 1, "conclusion": "success"}
EVENT = {"repository": PR["head"]["repo"], "workflow_run": RUN}
CLAIM = {"path": "worker.go", "line": 2, "trigger": "delayed cancellation", "impact": 8,
         "confidence": 10, "consequence": "retry escapes cancellation", "evidence": "test",
         "requirement": False, "private": False}


@patch.dict(os.environ, ANTHROPIC_KEY="test")
class ModelResponse(unittest.TestCase):
    def test_completed_review_after_thinking(self):
        response = {"stop_reason": "end_turn", "content": [
            {"type": "thinking"}, {"type": "text", "text": '{"covered":["worker.go"],"findings":[]}'}
        ]}
        with patch.object(gate, "request", return_value=response) as request:
            self.assertEqual(gate.assess(REPO, ["worker.go"], "diff", PR), ([], []))
            self.assertEqual(request.call_args.args[2]["max_tokens"], 24576)

    def test_incomplete_review_rejected_even_with_valid_json(self):
        for reason, message in [("max_tokens", "output limit"), ("refusal", "Incomplete model response")]:
            response = {"stop_reason": reason, "content": [
                {"type": "text", "text": '{"covered":["worker.go"],"findings":[]}'}
            ]}
            with self.subTest(reason=reason), patch.object(gate, "request", return_value=response) as request:
                with self.assertRaisesRegex(gate.Block, message):
                    gate.assess(REPO, ["worker.go"], "diff", PR)
                request.assert_called_once()


class Decisions(unittest.TestCase):
    def decide(self, candidate, state="confirmed", **changes):
        findings = {"covered": ["worker.go"], "findings": [candidate]}
        second = {"checks": [{"index": 0, "state": state, "finding": {**candidate, **changes}}]}
        with patch.object(gate, "model", side_effect=[findings, second]):
            return gate.assess(REPO, ["worker.go"], "diff", PR)

    def test_documentation_never_blocks(self):
        self.assertEqual(self.decide(dict(CLAIM, impact=3)), ([], []))

    def test_limited_defect(self):
        self.assertEqual(len(self.decide(dict(CLAIM, impact=6))[1]), 1)

    def test_cancellation(self):
        self.assertEqual(self.decide(CLAIM)[0][0][0], "Fix")

    def test_counterevidence(self):
        self.assertEqual(self.decide(CLAIM, "refuted"), ([], []))

    def test_explicit_requirement(self):
        self.assertEqual(self.decide(dict(CLAIM, impact=5, requirement=True))[0][0][0], "Fix")

    def test_unverified_risk_is_not_a_fix(self):
        self.assertEqual(self.decide(dict(CLAIM, impact=9), "uncertain", confidence=5)[0][0][0], "Verify")
        self.assertFalse(self.decide(CLAIM, "uncertain", confidence=5)[0])

    def test_bad_scores(self):
        for value in (None, False, 0, 11, 8.5, "8"):
            with self.assertRaises(gate.Block):
                self.decide(dict(CLAIM, confidence=value))

    def test_partial_coverage(self):
        with patch.object(gate, "model", return_value={"covered": [], "findings": []}):
            with self.assertRaises(gate.Block):
                gate.assess(REPO, ["worker.go"], "diff", PR)

    def test_private_finding_and_markup(self):
        rendered = gate.render("BLOCK", BASE, HEAD, PIN, [("Fix", dict(CLAIM, private=True))], [], report=42)
        self.assertNotIn("delayed cancellation", rendered)
        self.assertIn("8/10", rendered)
        self.assertNotIn("@", gate.display("@someone\n" + chr(96)))

    def test_pin_exception_is_exact(self):
        text = f"@@\n CROWN_CORE_REPOSITORY=FolkiDevv/CrownDesktop\n-CROWN_CORE_REF={HEAD}\n+CROWN_CORE_REF={PIN}\n"
        merged = [{"merged_at": "yesterday", "merge_commit_sha": PIN,
                   "base": {"ref": "dev", "repo": {"full_name": "FolkiDevv/CrownDesktop"}}}]
        builds = {"workflow_runs": [{"head_branch": "dev", "head_sha": PIN, "conclusion": "success"}]}
        with patch.object(gate, "github", side_effect=[merged, builds]):
            self.assertFalse(gate.protected(REPO, ["fork.properties"], text))
        self.assertTrue(gate.protected(REPO, ["fork.properties", "x.kt"], text))
        self.assertTrue(gate.protected(REPO, ["fork.properties"], text + "+++ EXTRA\n"))
        with patch.object(gate, "github", side_effect=[merged, {"workflow_runs": []}]):
            self.assertTrue(gate.protected(REPO, ["fork.properties"], text))


def merged(sha, **changes):
    return {"merged_at": "yesterday", "merge_commit_sha": sha,
            "base": {"ref": "develop", "repo": {"full_name": REPO}}, **changes}


class Release(unittest.TestCase):
    """HEAD <- MID <- the last release. SIDE came in as the second parent of HEAD."""
    MID, SIDE, LAST = "d" * 40, "e" * 40, "f" * 40

    def setUp(self):
        self.extra = []
        self.commits = [{"sha": self.SIDE, "parents": [{"sha": self.LAST}]},
                        {"sha": self.MID, "parents": [{"sha": self.LAST}]},
                        {"sha": HEAD, "parents": [{"sha": self.MID}, {"sha": self.SIDE}]}]
        self.total = 3
        self.pulls = {HEAD: [merged(HEAD)], self.MID: [merged(self.MID)]}

    def github(self, repo, path, body=None, method=None):
        if path.startswith(f"compare/{HEAD}...{BASE}?"):
            return {"files": self.extra}
        if path.startswith(f"compare/{BASE}...{HEAD}?"):
            page = int(path.rsplit("=", 1)[1])
            return {"total_commits": self.total, "commits": self.commits[(page - 1) * 2:page * 2]}
        return self.pulls[path.split("/")[1]]

    def count(self):
        with patch.object(gate, "github", side_effect=self.github):
            return gate.released(REPO, BASE, HEAD)

    def test_every_change_has_its_own_pr(self):
        self.assertEqual(self.count(), 2)

    def test_change_without_its_own_merged_pr(self):
        for pulls in ([], [merged(self.MID, merged_at=None)], [merged(HEAD)],
                      [merged(self.MID, base={"ref": "main", "repo": {"full_name": REPO}})],
                      [merged(self.MID, base={"ref": "develop", "repo": {"full_name": "other/Crown"}})]):
            self.pulls[self.MID] = pulls
            with self.subTest(pulls=pulls), self.assertRaisesRegex(gate.Block, "its own PR"):
                self.count()

    def test_hotfix_not_merged_back(self):
        self.extra = [{"filename": "worker.go"}]
        with self.assertRaisesRegex(gate.Block, "Merge them back"):
            self.count()

    def test_unread_commits(self):
        self.total = 4
        with self.assertRaisesRegex(gate.Block, "every release commit"):
            self.count()

    def test_only_the_source_branch_into_main(self):
        for repo, head, base, expected in [
                (REPO, "develop", "main", True), (REPO, "hotfix/x", "main", False),
                (REPO, "main", "develop", False), (REPO, "feature", "develop", False),
                ("FolkiDevv/CrownDesktop", "dev", "main", True),
                ("FolkiDevv/device-farm", "main", "main", False)]:
            with self.subTest(repo=repo, head=head, base=base):
                self.assertIs(gate.is_release(repo, {"head": {"ref": head}, "base": {"ref": base}}), expected)


class Publishing(unittest.TestCase):
    def setUp(self):
        self.pr = PR
        self.ci = RUN
        self.writes = []
        self.files = ["worker.go"]
        self.claims = []
        self.advice = []
        self.reviews = []

    def github(self, repo, path, body=None, method=None):
        if body is not None:
            self.writes.append((path, body))
            if body.get("event") == "APPROVE":
                return {"state": "APPROVED", "commit_id": HEAD}
            return {}
        if path == "pulls/7":
            return self.pr
        if path.startswith("compare/"):
            return {"status": "ahead", "behind_by": 0}
        if path.startswith("actions/"):
            return {"workflow_runs": [self.secrets if "secrets.yml" in path else self.ci]}
        if path.startswith("pulls/7/reviews?"):
            return self.reviews
        if path.startswith("issues/7/comments?"):
            return []
        raise AssertionError(path)

    def execute(self, event=EVENT):
        with (patch.dict(os.environ, POLICY_REVISION=PIN, GITHUB_RUN_ID="11"),
              patch.object(gate, "github", side_effect=self.github),
              patch.object(gate, "diff", return_value=(self.files, "diff")),
              patch.object(gate, "assess", return_value=(self.claims, self.advice)) as assess):
            gate.run(event["repository"]["full_name"], event)
            return assess

    def approvals(self):
        return [b["commit_id"] for _, b in self.writes if b.get("event") == "APPROVE"]

    def test_exact_head(self):
        with patch.object(gate, "request") as remote:
            self.execute()
            remote.assert_not_called()
        self.assertEqual(self.approvals(), [HEAD])
        self.assertEqual(self.writes[-1][1]["state"], "success")

    def release(self, source="develop"):
        self.pr = {**PR, "head": {**PR["head"], "ref": source}, "base": {**PR["base"], "ref": "main"}}

    def test_release_approved_without_model_review(self):
        self.release()
        self.files = ["fork.properties"]
        with patch.object(gate, "released", return_value=3) as released:
            self.execute().assert_not_called()
        released.assert_called_once_with(REPO, BASE, HEAD)
        self.assertEqual(self.approvals(), [HEAD])
        self.assertTrue(any("Release. 3 change(s)" in b.get("body", "") for _, b in self.writes))
        self.assertEqual(self.writes[-1][1]["state"], "success")

    def test_release_blocked(self):
        self.release()
        with patch.object(gate, "released", side_effect=gate.Block("unreviewed")):
            with self.assertRaises(gate.Block):
                self.execute()
        self.assertEqual(self.approvals(), [])
        self.assertTrue(any(b.get("state") == "failure" for _, b in self.writes))

    def test_release_needs_green_ci(self):
        self.release()
        self.ci = {**RUN, "conclusion": "failure"}
        with patch.object(gate, "released", return_value=3), self.assertRaises(gate.Block):
            self.execute()
        self.assertEqual(self.approvals(), [])

    def test_hotfix_into_main_still_manual(self):
        self.release("hotfix/x")
        with self.assertRaises(gate.Block):
            self.execute()
        self.assertEqual(self.approvals(), [])

    def test_protected(self):
        self.files = [".github/workflows/ci.yml"]
        self.execute()
        self.assertFalse(self.approvals())
        self.assertEqual(self.writes[-1][1]["state"], "failure")

    def report_api(self, url, headers, body=None):
        self.assertEqual(headers["Authorization"], "Bearer report-test")
        if body is None:
            self.assertEqual(url, "https://api.github.com/repos/FolkiDevv/review-findings")
            return dict(id=gate.REPORT_REPO_ID, full_name=gate.REPORT_REPO, private=True,
                        visibility="private", has_issues=True, archived=False)
        self.assertEqual(url, "https://api.github.com/repos/FolkiDevv/review-findings/issues")
        self.assertFalse(self.approvals())
        return dict(body=body["body"], number=42, html_url="https://github.com/FolkiDevv/review-findings/issues/42")

    @patch.dict(os.environ, REVIEW_FINDINGS_TOKEN="report-test")
    def test_one_private_report_for_mixed_findings(self):
        self.claims = [("Fix", dict(CLAIM, private=True, path="internal.go"))]
        self.advice = [dict(CLAIM, impact=5, trigger="public text"),
                       dict(CLAIM, impact=6, private=True, trigger="hidden text")]
        with patch.object(gate, "request", side_effect=self.report_api) as api:
            self.execute()
        self.assertEqual(api.call_count, 2)
        report = api.call_args.args[2]["body"]
        for value in ("internal.go:2", "hidden text", "1. Fix", "2. Advisory", REPO, HEAD, BASE, PIN):
            self.assertIn(value, report)
        self.assertNotIn("public text", report)
        public = str(self.writes)
        for value in ("internal.go", "hidden text", "report-test"):
            self.assertNotIn(value, public)
        self.assertEqual(public.count("https://github.com/FolkiDevv/review-findings/issues/42"), 2)
        self.assertIn("public text", public)
        self.assertFalse(self.approvals())

    @patch.dict(os.environ, REVIEW_FINDINGS_TOKEN="report-test")
    def test_private_advisory_saved_before_approval(self):
        self.advice = [dict(CLAIM, impact=5, private=True)]
        with patch.object(gate, "request", side_effect=self.report_api):
            self.execute()
        self.assertEqual(self.approvals(), [HEAD])
        self.assertNotIn(CLAIM["trigger"], str(self.writes))
        self.assertIn("Private finding 1", str(self.writes))

    @patch.dict(os.environ, REVIEW_FINDINGS_TOKEN="report-test")
    def test_no_upload_to_wrong_or_public_target(self):
        self.advice = [dict(CLAIM, private=True)]
        target = self.report_api("https://api.github.com/repos/FolkiDevv/review-findings",
                                 {"Authorization": "Bearer report-test"})
        for change in (dict(id=1), dict(private=False), dict(visibility="public"),
                       dict(full_name="another/repo"), dict(archived=True), dict(has_issues=False)):
            with self.subTest(change=change), patch.object(gate, "request", return_value=target | change) as api:
                with self.assertRaises(gate.Block):
                    self.execute()
                api.assert_called_once()
                self.assertEqual(self.writes[-2][1]["state"], "failure")
                self.assertFalse(self.approvals())

    def test_private_delivery_failure_is_safe(self):
        self.advice = [dict(CLAIM, private=True)]
        for token in ("", "report-test"):
            with patch.dict(os.environ, REVIEW_FINDINGS_TOKEN=token), patch.object(gate, "request") as api:
                if token:
                    target = self.report_api("https://api.github.com/repos/FolkiDevv/review-findings",
                                             {"Authorization": "Bearer report-test"})
                    api.side_effect = [target, gate.Block("report-test " + CLAIM["trigger"])]
                with self.assertRaises(gate.Block):
                    self.execute()
                self.assertEqual(api.call_count, 2 if token else 0)
                self.assertFalse(self.approvals())
                self.assertNotIn("report-test", str(self.writes))
                self.assertNotIn(CLAIM["trigger"], str(self.writes))

    def test_farm_waits_for_both_workflows_in_either_order(self):
        repo = {"full_name": "FolkiDevv/device-farm"}
        self.pr = dict(PR, head=dict(PR["head"], repo=repo), base=dict(PR["base"], repo=repo, ref="main"))
        ci = dict(RUN, head_repository=repo, pull_requests=[self.pr])
        secrets = dict(ci, path=".github/workflows/secrets.yml", id=14)
        for first, last in [(ci, secrets), (secrets, ci)]:
            with self.subTest(first=first["path"]):
                self.writes.clear()
                self.ci, self.secrets = ci, secrets
                attr = "ci" if last is ci else "secrets"
                setattr(self, attr, dict(last, status="in_progress", conclusion=None))
                event = dict(repository=repo, workflow_run=first)
                self.execute(event).assert_not_called()
                self.assertEqual([(p, b["state"]) for p, b in self.writes], [(f"statuses/{HEAD}", "pending")])
                setattr(self, attr, dict(last, status="completed", conclusion="failure"))
                with self.assertRaises(gate.Block):
                    self.execute(event)
                self.assertEqual(self.writes[-2][1]["state"], "failure")
                self.assertFalse(self.approvals())
                setattr(self, attr, last)
                self.execute(dict(repository=repo, workflow_run=last))
                self.assertEqual(self.approvals(), [HEAD])

    def test_stale(self):
        self.pr = dict(PR, head=dict(PR["head"], sha=PIN))
        self.execute()
        self.assertEqual(self.writes, [])

    def test_changed_during_review(self):
        def changed(*args):
            self.pr = dict(PR, head=dict(PR["head"], sha=PIN))
            return [], []
        with (patch.dict(os.environ, POLICY_REVISION=PIN, GITHUB_RUN_ID="11"),
              patch.object(gate, "github", side_effect=self.github),
              patch.object(gate, "diff", return_value=(self.files, "diff")),
              patch.object(gate, "assess", side_effect=changed), self.assertRaises(gate.Block)):
            gate.run(REPO, EVENT)
        self.assertFalse(self.approvals())

    def test_approval_withdrawn_only_for_own_marker(self):
        self.reviews = [{"state": "APPROVED", "user": {"login": gate.BOT}, "body": text, "id": i}
                        for i, text in enumerate(["unrelated", gate.MARK + "\nprior approval"])]
        self.claims = [("Fix", CLAIM)]
        self.execute()
        self.assertEqual([p for p, _ in self.writes if p.endswith("dismissals")],
                         ["pulls/7/reviews/1/dismissals"])
        self.assertFalse(self.approvals())

    def test_bad_source(self):
        for run in (dict(RUN, actor={"login": "other"}), dict(RUN, pull_requests=[]),
                    dict(RUN, head_repository={"full_name": "other/Crown"})):
            with self.assertRaises(gate.Block):
                self.execute(dict(EVENT, workflow_run=run))
        self.assertFalse(self.writes)

    def test_red_or_superseded_ci(self):
        for ci in (dict(RUN, conclusion="failure"), dict(RUN, run_attempt=2)):
            self.ci = ci
            with self.assertRaises(gate.Block):
                self.execute()
        self.assertFalse(self.approvals())


if __name__ == "__main__":
    unittest.main()
