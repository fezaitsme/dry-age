# dry-age

## Tooling

**Always use `uv` — never bare `python` / `python3` / `pip`.**

- Run the app:     `uv run python main.py`
- One-off scripts: `uv run python -c "..."` or `uv run python path/to/script.py`
- REPL:            `uv run python`
- Add a dep:       `uv add <pkg>`  (dev: `uv add --group dev <pkg>`)

## Quality gates (poe tasks)

Run via `uv run poe <task>`:

- `uv run poe lint`      — ruff check
- `uv run poe lint-fix`  — ruff check --fix
- `uv run poe format`    — ruff format
- `uv run poe typecheck` — pyright
- `uv run poe check`     — lint + format + typecheck + pytest (run before declaring work done)

Tests: `uv run pytest`

Before reporting a task complete, run `uv run poe check` and `uv run pytest` and paste the result — don't claim green without evidence.

