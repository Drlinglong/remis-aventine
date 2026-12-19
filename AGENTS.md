# Aventine agent guide

Shared by Codex and Claude Code. Do not add a separate `CLAUDE.md` with its own
rules: Claude Code would then stop reading this file by default. If one is ever
needed, start it with `@AGENTS.md`.

## Verify a change

- Python: run `ruff check .`, `ruff format --check .` and `pytest --cov`. CI needs
  at least 90% coverage. Add useful tests instead of lowering the threshold.
- In a worktree that borrows another checkout's virtual environment, set
  `PYTHONPATH=src` first. The editable install otherwise imports the other
  checkout, so tests can pass without touching your change.
- Website: follow [web/README.md](web/README.md), and read
  [web/DESIGN.md](web/DESIGN.md) before changing the interface or public data.

## Work in a separate worktree

Other local research projects import `src/` from the main checkout by absolute
path. Switching its branch or moving modules can break or silently change their
runs. Make code changes in a new worktree based on `origin/main`, and look for
outside users before removing a module that seems unused.

## Protect the evidence

- Keep published scores and sealed runs unchanged. Release corrections as a new
  version, because readers need to trace what an earlier result was based on.
- When a judge prompt changes, bump `PROMPT_REVISION` in
  `src/remis_aventine/judge.py`. Old checkpoints could otherwise resume under new
  rules and mix incompatible judgments.
- While a human blind review is open, do not show the reviewer scores, pass rates
  or outputs from that run. Seeing them invalidates the review.
- Get the maintainer's approval for the scope and budget before paid model runs.

## Keep private material out

This repository is public, and pushed content cannot be reliably recalled. Never
commit API keys, exam items, answer keys, raw model responses, private notes or
unpublished paper results. `docs/private-notes` may be a separate nested
repository, so run `git rev-parse --show-toplevel` before committing near it.

## Deliver

Write commit messages in English. Open a pull request against `main` and leave
merging to the maintainer. See [CONTRIBUTING.md](CONTRIBUTING.md) for the rest.
