# Poetry support — Design

**Date:** 2026-05-14
**Status:** Approved (pending user review of this written spec)
**Extends:** [`2026-05-14-dry-age-design.md`](./2026-05-14-dry-age-design.md)

## Purpose

Add Python Poetry to dry-age's set of supported package managers by
writing the `solver.min-release-age` setting (introduced in Poetry 2.4.0)
to Poetry's user-level `config.toml`. Like the existing uv and npm
implementations, dry-age does not enforce the cooldown itself — it
configures the feature in the tool's own user-level config file and
lets the tool enforce it.

## Tool specifics

| Property                | Value                                                                                  |
| ----------------------- | -------------------------------------------------------------------------------------- |
| Tool name (registry id) | `poetry`                                                                               |
| Setting key (display)   | `solver.min-release-age`                                                               |
| Min supported version   | `2.4.0` — first release that ships `solver.min-release-age`                            |
| Value form on disk      | Bare TOML integer under a `[solver]` table (e.g. `[solver]\nmin-release-age = 7`)      |
| Config file name        | `config.toml`                                                                          |

User-level config directory, in order of precedence:

1. `$POETRY_CONFIG_DIR` if set and non-empty.
2. Windows: `%APPDATA%\pypoetry` (with the existing dry-age `APPDATA`
   fallback to `~/AppData/Roaming` when the env var is missing or empty).
3. macOS: `~/Library/Application Support/pypoetry`.
4. Linux/BSD: `$XDG_CONFIG_HOME/pypoetry` if `XDG_CONFIG_HOME` is set and
   non-empty; otherwise `~/.config/pypoetry`.

`POETRY_HOME` is **not** honored — Poetry's own docs document
`POETRY_HOME` as overriding the *data* directory, not the *config*
directory.

## Architecture fit

The existing `Tool` ABC (`dry_age/tools/base.py`) is unchanged. The
shared decision-tree driver (`dry_age.apply.apply_tool`), the read-only
gatherer (`dry_age.status.gather_status`), the reporter
(`dry_age.report`), and the CLI (`dry_age.cli`) are all unchanged.

`Tool.setting_key` is consumed only as a display string in user-facing
messages, so the fact that Poetry's key lives under a `[solver]` table
is a private detail of `PoetryTool.read_current_value` /
`PoetryTool.write_value`. No protocol expansion needed.

**Touched files:**

- `dry_age/tools/poetry_tool.py` — new.
- `dry_age/tools/__init__.py` — import + append `PoetryTool()` to
  `REGISTRY`, add to `__all__`.
- `tests/tools/test_poetry_tool.py` — new, mirrors
  `tests/tools/test_uv_tool.py`.
- `README.md` — one row added to the supported-tools table; example
  output blocks gain a `[poetry]` line.

Any existing tests that snapshot full-registry output (e.g.
`tests/test_cli.py`, `tests/test_report_text.py`,
`tests/test_report_json.py`) will need their fixtures or expected
outputs nudged to include the new third entry. Exact diffs belong in
the implementation plan, not this spec.

## `PoetryTool` implementation

### Class constants

```python
class PoetryTool(Tool):
    name: ClassVar[str] = "poetry"
    min_supported_version: ClassVar[Version] = Version("2.4.0")
    setting_key: ClassVar[str] = "solver.min-release-age"
```

### `detect_version()`

```python
_VERSION_LINE = re.compile(r"Poetry \(version\s+(\S+?)\)")
```

Run `poetry --version` through `dry_age.process.run`. The output is
`Poetry (version 2.4.1)` (verified locally against Poetry 2.4.1).
Apply the same contract as `UvTool.detect_version`:

- `None` when `run()` returns `None` (binary missing).
- `None` on non-zero exit.
- `None` if the regex doesn't match.
- `None` if `Version(...)` raises `InvalidVersion`.

### `config_path()`

```python
def config_path(self) -> Path:
    override = os.environ.get("POETRY_CONFIG_DIR")
    if override:
        return Path(override) / "config.toml"
    if sys.platform == "win32":
        appdata = os.environ.get("APPDATA")
        base = Path(appdata) if appdata else Path.home() / "AppData" / "Roaming"
        return base / "pypoetry" / "config.toml"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "pypoetry" / "config.toml"
    xdg = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg) if xdg else Path.home() / ".config"
    return base / "pypoetry" / "config.toml"
```

The empty-string check on `POETRY_CONFIG_DIR` and `XDG_CONFIG_HOME`
mirrors the existing `APPDATA` quirk on `UvTool.config_path` (see
commit `c2b8473`).

### `read_current_value()`

```python
def read_current_value(self) -> str | None:
    path = self.config_path()
    if not path.exists():
        return None
    doc = tomlkit.parse(path.read_text(encoding="utf-8"))
    solver = doc.get("solver")
    if solver is None:
        return None
    value = solver.get("min-release-age") if hasattr(solver, "get") else None
    return None if value is None else str(value)
```

- Returns `None` for missing file, missing `[solver]` table, or missing
  `min-release-age` key. **Absence is never an exception** — same
  invariant as the rest of the protocol.
- `tomlkit.parse` raises on corrupt TOML; the driver converts the
  exception to `Result(status=ERROR, ...)`.
- A user-written top-level dotted key (`solver.min-release-age = 7`)
  is parsed by `tomlkit` as a nested document, so the same
  `doc.get("solver")` lookup handles both on-disk layouts. Verified
  empirically by writing the dotted form and observing that Poetry
  itself reads it.

### `format_value(days)`

```python
def format_value(self, days: int) -> str:
    return str(days)
```

Identical to `NpmTool.format_value`. Poetry's docs are explicit that
the unit is **days**, so the integer passes straight through.

### `write_value(value)`

```python
def write_value(self, value: str) -> None:
    path = self.config_path()
    if path.exists():
        doc = tomlkit.parse(path.read_text(encoding="utf-8"))
    else:
        doc = tomlkit.document()
    solver = doc.get("solver")
    if solver is None:
        solver = tomlkit.table()
        doc["solver"] = solver
    solver["min-release-age"] = int(value)
    write_text_atomic(path, tomlkit.dumps(doc))
```

- Creates the `[solver]` table if absent; preserves other tables,
  keys, and comments via `tomlkit`.
- Writes the value as a TOML **integer**, not a string — verified by
  observing what `poetry config solver.min-release-age 7` produces on
  disk. `int(value)` is safe because `format_value` only ever returns
  a base-10 digit string.
- Top-level dotted layout survives the round-trip: when the existing
  file uses `solver.min-release-age = 7`, `doc.get("solver")` returns a
  table view backed by that dotted key, and assigning into it preserves
  the original layout. Verified empirically against Poetry 2.4.1, which
  uses `tomlkit` internally and exhibits the same behavior.

## Registry

```python
# dry_age/tools/__init__.py
from dry_age.tools.base import Tool
from dry_age.tools.npm_tool import NpmTool
from dry_age.tools.poetry_tool import PoetryTool
from dry_age.tools.uv_tool import UvTool

REGISTRY: list[Tool] = [UvTool(), NpmTool(), PoetryTool()]

__all__ = ["REGISTRY", "NpmTool", "PoetryTool", "Tool", "UvTool"]
```

Poetry is appended last so the existing fixtures in `test_cli.py` /
`test_report_*.py` change in a single, localized way (new third row /
new third record) rather than reordering existing output.

## Testing strategy

`tests/tools/test_poetry_tool.py` mirrors the structure of
`tests/tools/test_uv_tool.py`. The full case list:

1. `test_detect_version_parses_poetry_output` — stdout
   `"Poetry (version 2.4.1)\n"` → `Version("2.4.1")`.
2. `test_detect_version_handles_trailing_build_suffix` — stdout
   `"Poetry (version 2.4.1+abc)\n"` → `Version("2.4.1+abc")`. Sanity-
   checks the regex isn't too tight.
3. `test_detect_version_returns_none_when_missing` — `fake_process.missing`.
4. `test_detect_version_returns_none_on_nonzero_exit` — `returncode=1`.
5. `test_detect_version_returns_none_on_unparsable_output`.
6. `test_config_path_linux_default` — Linux, no env vars →
   `~/.config/pypoetry/config.toml`.
7. `test_config_path_linux_honors_xdg_config_home`.
8. `test_config_path_linux_ignores_empty_xdg_config_home` — mirrors the
   `APPDATA=""` quirk; empty string falls through to `~/.config`.
9. `test_config_path_macos` — `sys.platform="darwin"` → `~/Library/Application Support/pypoetry/config.toml`.
10. `test_config_path_windows` — `sys.platform="win32"` with `APPDATA`.
11. `test_config_path_windows_without_appdata`.
12. `test_config_path_windows_with_empty_appdata`.
13. `test_config_path_honors_poetry_config_dir` — `POETRY_CONFIG_DIR`
    overrides all of the above; parametrized over Linux/macOS/Windows.
14. `test_read_current_value_returns_none_when_file_missing`.
15. `test_read_current_value_returns_none_when_solver_table_missing` —
    file has `[experimental]\nfoo = true\n` but no `[solver]`.
16. `test_read_current_value_returns_none_when_key_missing` — file has
    `[solver]\nother = true\n`.
17. `test_read_current_value_returns_string_from_table_form` —
    `[solver]\nmin-release-age = 7\n` → `"7"`.
18. `test_read_current_value_returns_string_from_dotted_form` —
    top-level `solver.min-release-age = 7` → `"7"`. Pins the
    cross-layout invariant.
19. `test_format_value` — `format_value(7) == "7"`, `format_value(1) == "1"`.
20. `test_write_value_creates_file` — config dir doesn't exist; after
    `write_value("7")` the file contains a `[solver]` table with
    `min-release-age = 7`.
21. `test_write_value_preserves_other_tables_and_comments` — pre-existing
    `# top comment\n[experimental]\nsystem-git-client = true\n` is
    intact and `min-release-age = 7` is added under a new `[solver]`
    table.
22. `test_write_value_updates_existing_table_form_in_place` — file has
    `[solver]\nmin-release-age = 14\n` → after `write_value("7")` the
    table form is preserved, no duplicate keys, value is `7`.
23. `test_write_value_preserves_top_level_dotted_form` — file has
    `solver.min-release-age = 14` (no `[solver]` table) → after
    `write_value("7")` the dotted layout survives and the value is
    `7`. Matches Poetry's own observed behavior.
24. `test_write_value_writes_integer_not_string` — read raw bytes,
    assert `min-release-age = 7` appears (not `min-release-age = "7"`).
    Pins the integer contract.
25. `test_min_supported_version_attribute` — class constants are what
    we say they are (`name == "poetry"`,
    `min_supported_version == Version("2.4.0")`,
    `setting_key == "solver.min-release-age"`).

No changes to:

- `tests/conftest.py` — the `fake_process` fixture works as-is.
- `tests/test_apply.py` / `tests/test_status.py` — they drive the
  protocol via an in-memory `FakeTool` and never iterate `REGISTRY`.

CLI/report fixtures (`tests/test_cli.py`,
`tests/test_report_text.py`, `tests/test_report_json.py`) need
straightforward updates wherever they assert on full-registry output;
the implementation plan will list those.

## README

The supported-tools table gains a row:

```
| poetry | `solver.min-release-age` | `2.4.0` | bare integer `N` | `~/.config/pypoetry/config.toml` (XDG; `~/Library/Application Support/pypoetry/config.toml` on macOS, `%APPDATA%\pypoetry\config.toml` on Windows). Honors `POETRY_CONFIG_DIR`. |
```

The two example output blocks (`status` and `apply`) gain a
`[poetry]` line so they stay synchronized with reality.

## Confirmed behaviors (verified locally)

These were verified empirically against Poetry 2.4.1 before locking the
design and are recorded here so future readers don't repeat the work:

1. `poetry --version` prints `Poetry (version 2.4.1)\n` — single line,
   parenthesized version. The regex's non-greedy `\S+?` plus closing-
   paren anchor also accepts PEP 440 local-version suffixes (e.g.
   `2.4.1+abc`) without retesting against Poetry itself.
2. `POETRY_CONFIG_DIR=/tmp/x poetry config solver.min-release-age 7`
   writes `[solver]\nmin-release-age = 7\n` to `/tmp/x/config.toml`
   (table form, unquoted integer).
3. Poetry reads `solver.min-release-age = 7` (top-level dotted form)
   correctly, and `poetry config solver.min-release-age 9` updates it
   in place without rewriting to table form.

## Out of scope (v1)

- **Per-project `pyproject.toml` / `poetry.toml` writes.** dry-age sets
  *user-level* policy only — same boundary as the existing uv/npm
  implementations.
- **`POETRY_HOME`** — overrides the data dir per Poetry's docs, not the
  config dir.
- **`solver.min-release-age-exclude` / `min-release-age-exclude-source`** —
  related Poetry settings that allow per-package or per-source
  overrides; not exposed by dry-age, same as uv's
  `exclude-newer-package` non-exposure.
- **Pre-2.4.0 backport** — versions below 2.4.0 produce
  `UPGRADE_REQUIRED`, matching the uv/npm pattern.
- **Removing or unsetting the key** — still a project-wide non-goal.
