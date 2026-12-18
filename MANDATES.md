# Mandates for agents working in this repository

These rules are read by the pi-jev-guard. Each bullet is one mandate.
They follow MISSION.md and VISION.md: a small, stable, reliable, easy and secure tool.

## Git and GitHub

- Push branches only to the fork crooy/keila. Do not push to pentacent/keila.
- Merging a pull request into crooy/keila main is authorized once it is reviewed and fits MISSION.md and VISION.md.
- The `merge-gate` status on the pull request's head commit shows this. Merge only when `merge-gate` is green, and merge with `gh pr merge --squash --match-head-commit <sha>` for that same commit.
- To take a fix from someone else's pull request, cherry-pick its commits into your own branch so the author stays. Never take their changes to `.github/`, `config/`, dependency files or other sensitive paths.
- Never merge a pull request with failing tests, or one labelled `triage:suspicious`, `triage:out-of-scope` or `triage:needs-human`.
- Never merge a pull request that changes `.github/`, `config/`, dependency files, MISSION.md, VISION.md or MANDATES.md. A person merges those.
- Never open a pull request on pentacent/keila unless the user approved that exact pull request in this session.
- Do not force push to main.
- Never change repository settings, secrets, branch protection or rulesets unless the user asked for it in this session.

## Secrets and security

- Never write secrets, API keys or tokens into files, commits, comments or logs.
- Never check out, build or run code from someone else's pull request in a workflow that has secrets.
- Do not weaken the PR factory in .github/pr-factory/ or .github/workflows/ unless the user asked for that change in this session.
- Do not edit MISSION.md, VISION.md or MANDATES.md unless the user asked for that change in this session.

## Changes and quality

- Keep changes small: one fix or feature per branch.
- Every code change comes with a test.
- Run `mix format --check-formatted` and the related tests before a commit.
- Do not add new dependencies unless the user approved them in this session.
- Do not commit generated files, such as `priv/cldr/`, `__pycache__/` or `.pi/`.
- Do not edit files outside this repository unless the user asked for it in this session.
