# Review guide for Keila

Keila is an Elixir/Phoenix newsletter app (LiveView, Ecto, PostgreSQL, Oban, Swoosh).

Focus on:
- Correctness and security: authorization per project, secrets in sender configs, XSS in templates, SQL injection in raw queries.
- Upstream conventions: sender adapters live in `lib/keila/mailings/sender_adapters/` and follow the Postmark/Mailgun shape; new runtime settings go in `config/runtime.exs` with an entry in its error message.
- Tests in `test/` for new behaviour, in the existing test file for that area.
- Code under `extra/` is not AGPLv3; do not suggest moving code across that boundary.

Skip formatting nits; `mix format --check-formatted` runs in CI.
