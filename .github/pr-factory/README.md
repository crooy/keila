# PR factory

The PR factory triages every pull request with a model. It reviews only the pull requests labelled `needs-review`. Merge rules are in `MANDATES.md`.

```
pull request opened or updated
        │
        ▼
  hard rules (no model) ──► triage:needs-human  (draft mission, big diff, sensitive files)
        │                ──► triage:suspicious  (author has more than 3 open pull requests)
        ▼
  triage model (jev) ─────► triage:suspicious / triage:out-of-scope / triage:needs-human
        │
        ▼  genuine fix or improvement that fits MISSION.md and VISION.md
  needs-review ──► review model ──► one comment on the pull request
                                          │
                                          ▼
               merged once reviewed and in line with the mission
```

## Setup

1. Set a monthly credit limit on the OpenRouter key. Anyone can open pull requests, so this limit is the real cost cap.
2. Add the key as the repository secret `OPENROUTER_API_KEY`. Without it, both jobs skip and nothing is labelled.
3. Write `MISSION.md` and `VISION.md`, then remove the draft marker line at the top of each. Until then, every pull request gets `triage:needs-human`.
4. Protect `main`: require a pull request and passing tests before merging, and include administrators. Never make the factory a required check.
5. Optional: set the repository variables `PR_FACTORY_TRIAGE_MODEL` and `PR_FACTORY_REVIEW_MODEL` to other OpenRouter model names.

The script creates its four labels itself on the first run.

## Security model

- The workflow uses `pull_request_target`. It runs from the default branch, with secrets, even for forks and first-time contributors. It never checks out, builds or runs code from the pull request. It reads the diff through the GitHub API only.
- A pull request cannot change the factory. The script, the guide and the mission files come from the default branch. Pull requests to other branches are ignored.
- The title, body and diff are untrusted. They reach the model wrapped as data. The model is told that instructions in them mean abuse.
- Triage sets one label from a fixed list. The model output must be one JSON object with exactly the expected types. Anything else, and any error, becomes `triage:needs-human`.
- Hard rules run before the model and the model cannot overrule them: draft mission files, big diffs, too many files, more than 3 open pull requests by the author, and sensitive paths. Sensitive paths include `.github/`, `config/`, `ops/`, migrations, dependency and lock files, Dockerfiles and shell scripts. Renamed files count with both names.
- `triage:suspicious` and `triage:out-of-scope` stay on new commits without a new model call. A maintainer removes them to triage again.
- Every new commit, title or body edit, retarget or draft conversion first removes `needs-review` and marks an old review as outdated. Only then does triage run.
- A title or body edit never calls the model and never starts a review by itself. It ends in `triage:needs-human`.
- The triage verdict is stored as a commit status (`pr-factory/triage`) on the head commit. Each commit costs one model call at most.
- A review covers one head commit. The diff is fetched for exactly that commit. The comment is posted only if the pull request still points at it and still has `needs-review`.
- Only people with triage access can add `needs-review` by hand. Labels added by bots do not start a review.
- A review also checks that `needs-review` is still there before it calls the model, and checks the base commit again before it posts.
- The review is posted inside a code block. Links, @mentions, images and HTML in it do not render. Hidden Unicode direction characters are removed.
- The jobs have the smallest token permissions: read contents, write issues for labels and comments, and write commit statuses for the triage cache. They cannot push or merge.
- `actions/checkout` is pinned to a commit. The script uses only the Python standard library.
- The factory only labels and comments. Its token cannot merge. Merge rules are in `MANDATES.md`.
