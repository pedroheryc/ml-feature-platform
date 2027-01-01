# Contributing

Synthetic customer history → parquet sources → Feast feature views → historical retrieval.

## Commands (run from repo root)

```bash
uv sync --locked                                # install the locked environment
uv run --no-sync pytest                         # must pass before any commit
uv run --no-sync ruff check . && uv run --no-sync ruff format --check .
uv run --no-sync feature-data                   # writes feature_repo/data/
uv run --no-sync feast -c feature_repo apply    # registers the definitions
```

After changing dependencies in `pyproject.toml`, run `uv lock` and commit `uv.lock` in the
same commit.

## Structure

- `src/feature_platform/data.py`: seeded signups, billing snapshots and support snapshots
- `src/feature_platform/cli.py`: `feature-data`
- `feature_repo/definitions.py`: entity, sources and feature views; the source of truth for
  feature names and types
- `feature_repo/feature_store.yaml`: registry and store settings
- `tests/`: tests copy `feature_repo` into tmp dirs and never depend on `feature_repo/data/`
- `docs/decisions.md`: append a decision when making a non-obvious choice

## Conventions

- English for code, docs, issues, PRs. Python 3.11+, ruff, line length 100.
- One logical change per commit; imperative subject (`Add billing feature view`).
  No `Co-Authored-By` trailers.
- Work on `feat/<issue-number>-<slug>` branches; open a PR that links the issue.
  Never push to `main`, never merge.
- `feature_repo/` holds only definitions: Feast imports every Python file in it.
- A snapshot may only use what happened before its `event_timestamp`.
- If the README example output changes, update it in the same commit and explain why.

## Publication limits

- Only synthetic or public data with a compatible license. No employer code, data,
  names or infrastructure.
- Never commit `feature_repo/data/`, `.venv/`, secrets or tokens.
- Commit author/email come from the repo-local git config set by the owner; do not
  change them. Do not invent activity: every commit must be a useful, tested change.
