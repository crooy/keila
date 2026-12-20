"""Merge gate: decide if a pull request may be merged, and record it as a commit status.

The gate never merges. It sets the commit status `merge-gate` on the head commit:
- success: every rule below holds, so an agent may merge (see MANDATES.md)
- pending: something is still running or missing
- failure: a rule is broken, or a person must merge this one

Rules:
1. The pull request is open, not a draft, and targets the default branch.
2. It has the `needs-review` label and no `triage:` label.
   No other open pull request points at the same head commit.
3. It changes no sensitive path (same list as the PR factory).
4. Every required check passed on the head commit, and no other check or status failed.
5. Nobody with write access asked for changes.
6. It was reviewed for this exact head commit:
   - from a branch in this repository, with every commit written by a person with
     write access: the PR factory review status says "Looks good";
   - otherwise (another repository, or a commit by someone else): a person with
     write access approved it, because
     a model review of outside code can be steered by that code.

Like factory.py it never checks out or runs code from the pull request.
"""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path

# python -I drops the script directory from sys.path. This directory comes from
# the default branch, so adding it back is safe.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from factory import (  # noqa: E402
    LABEL_REVIEW,
    REVIEW_CONTEXT,
    SENSITIVE_PATHS,
    STATUS_CONTEXT,
    GitHub,
    Refuse,
    log,
)

GATE_CONTEXT = "merge-gate"
BOT = "github-actions[bot]"
# Check runs that must exist and pass. Reusable test jobs are named "<caller job> / <job name>".
REQUIRED_CHECKS = (
    "test-agplv3 / Test (WITH_EXTRA=0, KEILA_CLOUD=0)",
    "test-with-extra / Test (WITH_EXTRA=1, KEILA_CLOUD=0)",
    "Lint workflows",
    "PR factory tests",
)
OWN_CHECKS = {"merge gate"}
OWN_STATUSES = {GATE_CONTEXT, STATUS_CONTEXT, REVIEW_CONTEXT}
WRITE_PERMISSIONS = {"admin", "maintain", "write"}


@dataclass(frozen=True)
class Facts:
    """Everything the decision needs, gathered from the API first."""

    pr: dict
    labels: set[str]
    files: list[str]
    checks: list[dict]  # latest run per name: {"name", "status", "conclusion"}
    statuses: list[dict]  # latest per context: {"context", "state", "creator", "description"}
    reviews: list[dict]
    writers: set[str]  # reviewers and commit authors who have write access now
    commit_authors: set[str | None]  # GitHub logins; None for an unknown author
    other_prs: int  # other open pull requests with the same head commit


@dataclass(frozen=True)
class Decision:
    state: str  # success | pending | failure
    reason: str


def same_repo(pr: dict) -> bool:
    head_repo = pr["head"].get("repo") or {}
    return head_repo.get("full_name") == pr["base"]["repo"]["full_name"]


def latest_reviews(reviews: list[dict], writers: set[str]) -> dict[str, dict]:
    """Latest approving, blocking or dismissed review per person with write access."""
    latest: dict[str, dict] = {}
    for r in reviews:  # the API returns them oldest first
        login = (r.get("user") or {}).get("login")
        if login in writers and r.get("state") in ("APPROVED", "CHANGES_REQUESTED", "DISMISSED"):
            latest[login] = r
    return latest


# A queued run has no start time yet. It sorts after every real time, so it
# replaces an older finished run and the gate waits for it.
QUEUED = "9999"


def newest_per_name(checks: list[dict]) -> list[dict]:
    """GitHub keeps one check run per workflow run, so a re-run or a newer run
    leaves the old result behind. Only the newest run of each name counts."""
    newest: dict[str, dict] = {}
    for c in checks:
        if c["name"] not in newest or c.get("started_at", QUEUED) > newest[c["name"]].get("started_at", QUEUED):
            newest[c["name"]] = c
    return list(newest.values())


def decide(f: Facts) -> Decision:
    pr, head = f.pr, f.pr["head"]["sha"]
    if pr["state"] != "open" or pr.get("draft"):
        return Decision("failure", "closed or draft")
    if pr["base"]["ref"] != pr["base"]["repo"]["default_branch"]:
        return Decision("failure", "does not target the default branch")
    triage = {l for l in f.labels if l.startswith("triage:")}
    if triage:
        return Decision("failure", f"labelled {sorted(triage)[0]}")
    if LABEL_REVIEW not in f.labels:
        return Decision("pending", "waiting for the needs-review label")
    if f.other_prs:
        return Decision("failure", "another open pull request has the same head commit")
    sensitive = sorted(p for p in f.files if SENSITIVE_PATHS.match(p))
    if sensitive:
        return Decision("failure", f"a person must merge: changes {sensitive[0]}")

    by_name = {c["name"]: c for c in f.checks}
    for c in f.checks:
        if c["name"] in OWN_CHECKS:
            continue
        if c["status"] != "completed":
            return Decision("pending", f"waiting for {c['name']}")
        if c["conclusion"] not in ("success", "neutral", "skipped"):
            return Decision("failure", f"{c['name']}: {c['conclusion']}")
    for name in REQUIRED_CHECKS:
        c = by_name.get(name)
        if c is None or c["status"] != "completed":
            return Decision("pending", f"waiting for {name}")
        if c["conclusion"] != "success":
            return Decision("failure", f"{name}: {c['conclusion']}")
    for s in f.statuses:
        if s["context"] in OWN_STATUSES:
            continue
        if s["state"] == "pending":
            return Decision("pending", f"waiting for {s['context']}")
        if s["state"] != "success":
            return Decision("failure", f"{s['context']}: {s['state']}")

    latest = latest_reviews(f.reviews, f.writers)
    if any(r["state"] == "CHANGES_REQUESTED" for r in latest.values()):
        return Decision("failure", "a maintainer asked for changes")

    if same_repo(pr) and f.commit_authors and f.commit_authors <= f.writers:
        review = next((s for s in f.statuses if s["context"] == REVIEW_CONTEXT and s["creator"] == BOT), None)
        if review is None or review["state"] == "pending":
            return Decision("pending", "waiting for the PR factory review of this commit")
        if review["state"] != "success":
            return Decision("failure", f"review: {review['description'] or review['state']}")
        return Decision("success", "reviewed, tested, fits the rules")

    if any(r["state"] == "APPROVED" and r.get("commit_id") == head for r in latest.values()):
        return Decision("success", "approved by a maintainer, tested, fits the rules")
    return Decision("pending", "outside code: waiting for approval by a maintainer")


def gather(gh: GitHub, number: int) -> Facts:
    pr = gh.pull(number)
    head = pr["head"]["sha"]
    checks = []
    for page in range(1, 11):
        batch = gh.call(f"/commits/{head}/check-runs?filter=latest&per_page=100&page={page}")["check_runs"]
        checks += [
            {"name": c["name"], "status": c["status"], "conclusion": c.get("conclusion"), "started_at": c.get("started_at") or QUEUED}
            for c in batch
        ]
        if len(batch) < 100:
            break
    checks = newest_per_name(checks)
    # The combined status endpoint returns the latest status per context.
    statuses = [
        {"context": s["context"], "state": s["state"], "creator": (s.get("creator") or {}).get("login"), "description": s.get("description") or ""}
        for s in gh.call(f"/commits/{head}/status?per_page=100")["statuses"]
    ]
    reviews = list(gh.pages(f"/pulls/{number}/reviews"))
    reviewers = {(r.get("user") or {}).get("login") for r in reviews}
    commits = list(gh.pages(f"/pulls/{number}/commits", limit=3))
    if len(commits) >= 250:  # GitHub lists at most 250 commits per pull request
        raise Refuse("too many commits to check their authors")
    commit_authors = {(c.get("author") or {}).get("login") for c in commits} | {(c.get("committer") or {}).get("login") for c in commits}
    commit_authors.discard("web-flow")  # GitHub's own committer for web edits and merges
    writers = {
        login
        for login in (reviewers | commit_authors) - {None}
        if gh.call(f"/collaborators/{login}/permission")["permission"] in WRITE_PERMISSIONS
    }
    other_prs = sum(1 for p in gh.call(f"/commits/{head}/pulls") if p["number"] != number and p["state"] == "open")
    return Facts(
        pr=pr,
        labels=gh.labels(number),
        files=gh.files(number),
        checks=checks,
        statuses=statuses,
        reviews=reviews,
        writers=writers,
        commit_authors=commit_authors,
        other_prs=other_prs,
    )


def pull_numbers(gh: GitHub) -> list[int]:
    if os.environ.get("PR_NUMBER"):
        return [int(os.environ["PR_NUMBER"])]
    sha = os.environ.get("HEAD_SHA", "")
    open_prs = list(gh.pages("/pulls?state=open"))
    if sha:  # workflow_run: the open pull requests whose head is this commit
        return [p["number"] for p in open_prs if p["head"]["sha"] == sha]
    return [p["number"] for p in open_prs]  # scheduled sweep


def evaluate(gh: GitHub, number: int) -> None:
    try:
        facts = gather(gh, number)
        head = facts.pr["head"]["sha"]
        decision = decide(facts)
    except Exception as e:  # noqa: BLE001 - fail closed: an old green must not survive an error
        head = gh.pull(number)["head"]["sha"]
        reason = str(e) if isinstance(e, Refuse) else f"gate error {type(e).__name__}"
        decision = Decision("failure", f"a person must look: {reason}")
    # A newer commit gets its own evaluation. Never label it with this result.
    if gh.pull(number)["head"]["sha"] != head:
        log(f"#{number}: head moved, skipped")
        return
    current = next((s for s in gh.call(f"/commits/{head}/status")["statuses"] if s["context"] == GATE_CONTEXT), None)
    if current and current["state"] == decision.state and current.get("description") == decision.reason[:140]:
        log(f"#{number} {head[:9]}: unchanged: {decision.state}")
        return  # GitHub keeps at most 1000 statuses per commit and context
    gh.call(
        f"/statuses/{head}",
        method="POST",
        body={"state": decision.state, "context": GATE_CONTEXT, "description": decision.reason[:140]},
    )
    log(f"#{number} {head[:9]}: {decision.state}: {decision.reason}")


def main() -> int:
    gh = GitHub(os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_TOKEN"])
    failed = 0
    for number in pull_numbers(gh):
        try:
            evaluate(gh, number)
        except Exception as e:  # noqa: BLE001 - one bad pull request must not stop the sweep
            failed += 1
            log(f"::error::#{number}: {type(e).__name__}: {e}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
