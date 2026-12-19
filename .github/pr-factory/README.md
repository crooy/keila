# PR factory

PR stands for pull request.

Every pull request goes through three checks. The merge gate combines them into one status, `merge-gate`. When it is green, an agent may merge the pull request (see `MANDATES.md`).

```
pull request opened or updated
 │
 ├─ Tests ───────────── tests, compile warnings, formatting      (ci.yml)
 ├─ Workflow checks ─── workflow lint, PR factory tests          (workflow-checks.yml)
 └─ PR factory ──────── hard rules + model triage → one label      (pr-factory.yml)
                        needs-review → diff review → status pr-factory/review
 │
 ▼
merge gate ──► status merge-gate on the head commit             (merge-gate.yml)
   green   : needs-review, all checks passed, reviewed for this commit,
             no sensitive files changed, nobody asked for changes
   pending : something still runs, or the review or label is missing
   red     : a check failed, a triage: label, or a person must merge
```

Who reviews what:

| Pull request from | Review the merge gate needs |
|---|---|
| A branch in this repository, and every commit is by someone with write access | The PR factory review says "Looks good" for this commit |
| Another repository, or any commit by someone else | Approval of this commit by a person with write access. The PR factory review helps that person. |

A model review of outside code can be steered by that code. That is why outside pull requests need a person.

An agent can take over a fix from an outside pull request. It cherry-picks the commits into its own branch, which keeps the author. It never takes changes to sensitive paths. The commits keep their outside author, so the merge gate still needs a person's approval.

The triage step:

```
  hard rules (no model) ──► triage:needs-human  (draft mission, big diff, sensitive files)
                        ──► triage:suspicious  (author has more than 3 open pull requests)
  triage model (Mistral 5 Nano) ─────► triage:suspicious / triage:out-of-scope / triage:needs-human
                        ──► needs-review  (genuine fix or improvement that fits the mission)
```

## Setup

1. Set a monthly credit limit on the OpenRouter key. Anyone can open pull requests, so this limit is the real cost cap.
2. Add the key as the repository secret `OPENROUTER_API_KEY`. Without it, the model steps skip and the factory sets no labels.
3. Keep `MISSION.md` and `VISION.md` up to date. A draft marker line at the top of either one sends every pull request to a person.
4. Protect `main`: require a pull request and the status check `merge-gate`. Do not include administrators. Then you can still merge changes that need a person, such as changes to `.github/`.
5. Also turn on "Require branches to be up to date before merging". Then the checks always ran against the latest `main`.
6. Optional: set the repository variables `PR_FACTORY_TRIAGE_MODEL` and `PR_FACTORY_REVIEW_MODEL` to other OpenRouter model names. The defaults are `mistralai/mistral-5-nano` for triage and `mistralai/mistral-5-flash` for the review.

The script creates its four labels itself on the first run.

## Security model

- The workflow uses `pull_request_target`. It runs from the default branch, with secrets, even for forks and first-time contributors. It never checks out, builds or runs code from the pull request. It reads the diff through the GitHub API only.
- A pull request cannot change the factory. The script, the guide and the mission files come from the default branch. Pull requests to other branches are ignored.
- The title, body and diff are untrusted. They reach the model wrapped as data. The prompt tells the model that instructions in them mean abuse.
- Triage sets one label from a fixed list. The model must answer with one JSON (JavaScript Object Notation) object with exactly the expected types. Anything else, and any error, becomes `triage:needs-human`.
- Hard rules run before the model and the model cannot overrule them: draft mission files, big diffs, too many files, more than 3 open pull requests by the author, and sensitive paths. Sensitive paths include `.github/`, `config/`, `ops/`, migrations, dependency and lock files, Dockerfiles and shell scripts. Renamed files count with both names.
- `triage:suspicious` and `triage:out-of-scope` stay on new commits without a new model call. A maintainer removes them to triage again.
- Every new commit, title or body edit, retarget or draft conversion first removes `needs-review` and marks an old review as outdated. Only then does triage run.
- A title or body edit never calls the model and never starts a review by itself. It ends in `triage:needs-human`.
- The factory stores the triage verdict as a commit status (`pr-factory/triage`) on the head commit. Each commit costs one model call at most.
- A review covers one head commit. The factory fetches the diff for exactly that commit. It posts the comment only if the pull request still points at it and still has `needs-review`.
- Only people with triage access can add `needs-review` by hand. Labels added by bots do not start a review.
- A review also checks that `needs-review` is still there before it calls the model, and checks the base commit again before it posts.
- The factory posts the review inside a code block. Links, @mentions, images and HTML (web page markup) in it do not render. The factory removes hidden Unicode direction characters.
- The jobs have the smallest token permissions: read contents, write issues for labels and comments, and write commit statuses for the triage cache. They cannot push or merge.
- The workflows pin `actions/checkout` to a commit. The script uses only the Python standard library.
- The factory only labels and comments. Its token cannot merge. Merge rules are in `MANDATES.md`.
- The merge gate reads only data from the GitHub application programming interface (API). It never merges. A green gate needs the review of the exact head commit, so new commits make it pending again.
- The gate reads the review verdict from the commit status `pr-factory/review`, set by `github-actions[bot]`. It never reads the free text of the review.
- The gate checks the current write access of every reviewer before it counts an approval or a request for changes.
- A sweep every 15 minutes updates the gate for all open pull requests, so it misses no change.

## Tests

Run the PR factory tests with:

```
PYTHONDONTWRITEBYTECODE=1 python3 -I -m unittest discover -s .github/pr-factory/tests
```
