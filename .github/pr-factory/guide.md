# Review guide for Keila

Keila is an Elixir/Phoenix newsletter app (LiveView, Ecto, PostgreSQL, Oban, Swoosh).

Read MISSION.md and VISION.md first. Say clearly when a change does not fit them.

Focus on:
- Correctness and security: authorization per project, secrets in sender configs, XSS in templates, SQL injection in raw queries.
- Keila conventions: sender adapters live in `lib/keila/mailings/sender_adapters/` and follow the Postmark and Mailgun shape. New runtime settings go in `config/runtime.exs` with an entry in its error message.
- Tests in `test/` for new behaviour, in the existing test file for that area.
- Code under `extra/` has a different license than the rest. Do not suggest moving code between `extra/` and the rest.

Skip formatting comments. The tests check formatting with `mix format --check-formatted`.
