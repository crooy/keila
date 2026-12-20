"""Tests for gate.py. Run: python3 -I -m unittest discover -s .github/pr-factory/tests"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import gate as g  # noqa: E402

HEAD = "a" * 40
REPO = {"full_name": "crooy/keila", "default_branch": "main"}
PR = {"state": "open", "draft": False, "head": {"sha": HEAD, "repo": REPO}, "base": {"ref": "main", "repo": REPO}}
FORK = {**PR, "head": {"sha": HEAD, "repo": {"full_name": "someone/keila"}}}
CHECKS = [{"name": n, "status": "completed", "conclusion": "success"} for n in g.REQUIRED_CHECKS]
REVIEWED = {"context": "pr-factory/review", "state": "success", "creator": "github-actions[bot]", "description": "Looks good"}
APPROVED = {"user": {"login": "ronald"}, "state": "APPROVED", "commit_id": HEAD}


def facts(**kw):
    base = dict(pr=PR, labels={"needs-review"}, files=["lib/a.ex"], checks=CHECKS, statuses=[REVIEWED],
                reviews=[], writers={"ronald", "maria", "agent"}, commit_authors={"agent"}, other_prs=0)
    base.update(kw)
    return g.Facts(**base)


class Gate(unittest.TestCase):
    def state(self, **kw):
        return g.decide(facts(**kw)).state

    def test_green_for_own_branch(self):
        self.assertEqual(self.state(), "success")

    def test_label_rules(self):
        self.assertEqual(self.state(labels=set()), "pending")
        self.assertEqual(self.state(labels={"needs-review", "triage:needs-human"}), "failure")

    def test_sensitive_paths_need_a_person(self):
        for path in [".github/workflows/x.yml", "MANDATES.md", "AGENTS.md", "config/runtime.exs", "mix.lock"]:
            with self.subTest(path=path):
                self.assertEqual(self.state(files=["lib/a.ex", path]), "failure")

    def test_every_required_check_must_pass(self):
        for name in g.REQUIRED_CHECKS:
            with self.subTest(name=name):
                rest = [c for c in CHECKS if c["name"] != name]
                self.assertEqual(self.state(checks=rest), "pending")
                failed = rest + [{"name": name, "status": "completed", "conclusion": "skipped"}]
                self.assertEqual(self.state(checks=failed), "failure")

    def test_other_checks_and_statuses(self):
        running = {"name": "extra", "status": "in_progress", "conclusion": None}
        self.assertEqual(self.state(checks=CHECKS + [running]), "pending")
        self.assertEqual(self.state(checks=CHECKS + [{**running, "status": "completed", "conclusion": "failure"}]), "failure")
        self.assertEqual(self.state(statuses=[REVIEWED, {"context": "x", "state": "error", "creator": "a", "description": ""}]), "failure")
        old_gate = {"context": "merge-gate", "state": "failure", "creator": "github-actions[bot]", "description": ""}
        self.assertEqual(self.state(statuses=[REVIEWED, old_gate]), "success")
        failed = {"name": "triage", "status": "completed", "conclusion": "failure"}
        self.assertEqual(self.state(checks=CHECKS + [failed]), "failure")

    def test_only_newest_run_of_a_check_counts(self):
        old = {"name": "triage", "status": "completed", "conclusion": "failure", "started_at": "2026-01-01T00:00:00Z"}
        new = {**old, "conclusion": "success", "started_at": "2026-01-02T00:00:00Z"}
        self.assertEqual(g.newest_per_name([old, new]), [new])
        self.assertEqual(g.newest_per_name([new, old]), [new])
        queued = {"name": "triage", "status": "queued", "conclusion": None, "started_at": g.QUEUED}
        self.assertEqual(g.newest_per_name([new, queued]), [queued])

    def test_review_status(self):
        self.assertEqual(self.state(statuses=[]), "pending")
        self.assertEqual(self.state(statuses=[{**REVIEWED, "state": "failure", "description": "Needs changes"}]), "failure")
        self.assertEqual(self.state(statuses=[{**REVIEWED, "state": "error"}]), "failure")
        self.assertEqual(self.state(statuses=[{**REVIEWED, "creator": "mallory"}]), "pending")

    def test_changes_requested_blocks(self):
        no = {"user": {"login": "maria"}, "state": "CHANGES_REQUESTED", "commit_id": HEAD}
        self.assertEqual(self.state(reviews=[no]), "failure")
        self.assertEqual(self.state(reviews=[no, {**no, "state": "APPROVED"}]), "success")
        self.assertEqual(self.state(reviews=[{**no, "user": {"login": "reader"}}]), "success")

    def test_outside_pull_request_needs_maintainer_approval(self):
        self.assertEqual(self.state(pr=FORK), "pending")
        self.assertEqual(self.state(pr=FORK, reviews=[APPROVED]), "success")
        self.assertEqual(self.state(pr=FORK, reviews=[{**APPROVED, "commit_id": "old"}]), "pending")
        self.assertEqual(self.state(pr=FORK, reviews=[APPROVED], writers={"maria"}), "pending")
        self.assertEqual(self.state(pr=FORK, reviews=[APPROVED, {**APPROVED, "state": "DISMISSED"}]), "pending")

    def test_any_triage_label_blocks(self):
        self.assertEqual(self.state(labels={"needs-review", "triage:new-kind"}), "failure")

    def test_same_head_in_two_pull_requests(self):
        self.assertEqual(self.state(other_prs=1), "failure")

    def test_commits_by_outsiders_need_a_person(self):
        self.assertEqual(self.state(commit_authors={"agent", "stranger"}), "pending")
        self.assertEqual(self.state(commit_authors={"agent", None}), "pending")
        self.assertEqual(self.state(commit_authors={"agent", "stranger"}, reviews=[APPROVED]), "success")

    def test_closed_draft_and_other_branch(self):
        self.assertEqual(self.state(pr={**PR, "state": "closed"}), "failure")
        self.assertEqual(self.state(pr={**PR, "draft": True}), "failure")
        self.assertEqual(self.state(pr={**PR, "base": {"ref": "dev", "repo": REPO}}), "failure")


class FakeGitHub:
    def __init__(self, heads, current=None):
        self.heads, self.posted, self.current = list(heads), [], current or []

    def pull(self, n):
        return {**PR, "head": {"sha": self.heads.pop(0) if len(self.heads) > 1 else self.heads[0], "repo": REPO}}

    def call(self, path, **kw):
        if kw.get("method") == "POST":
            self.posted.append((path, kw["body"]))
            return None
        return {"statuses": self.current}


class Evaluate(unittest.TestCase):
    def setUp(self):
        self._gather = g.gather
        g.gather = lambda gh, n: facts(pr=gh.pull(n))

    def tearDown(self):
        g.gather = self._gather

    def test_posts_status_on_head(self):
        gh = FakeGitHub([HEAD])
        g.evaluate(gh, 1)
        self.assertEqual(gh.posted, [(f"/statuses/{HEAD}", {"state": "success", "context": "merge-gate", "description": "reviewed, tested, fits the rules"})])

    def test_skips_identical_status(self):
        same = {"context": "merge-gate", "state": "success", "description": "reviewed, tested, fits the rules"}
        gh = FakeGitHub([HEAD], current=[same])
        g.evaluate(gh, 1)
        self.assertEqual(gh.posted, [])

    def test_error_fails_closed(self):
        def boom(gh, n):
            raise KeyError("x")
        g.gather = boom
        gh = FakeGitHub([HEAD])
        g.evaluate(gh, 1)
        self.assertEqual(gh.posted[0][1]["state"], "failure")

    def test_skips_when_head_moved(self):
        gh = FakeGitHub([HEAD, "b" * 40])
        g.evaluate(gh, 1)
        self.assertEqual(gh.posted, [])


if __name__ == "__main__":
    unittest.main()
