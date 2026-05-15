# Bun support — Design

**Date:** 2026-05-15
**Status:** Approved (pending user review of this written spec)
**Extends:** [`2026-05-14-dry-age-design.md`](./2026-05-14-dry-age-design.md)

## Purpose

Add Bun to dry-age's set of supported package managers by writing the
`install.minimumReleaseAge` setting (introduced in Bun 1.3.0) to Bun's
user-level `.bunfig.toml`. Like the existing uv / npm / poetry
implementations, dry-age does not enforce the cooldown itself — it
configures the feature in the tool's own user-level config file and
lets the tool enforce it.

## Tool specifics

| Property                | Value                                                                                            |
| ----------------------- | ------------------------------------------------------------------------------------------------ |
| Tool name (registry id) | `bun`                                                                                            |
| Setting key (display)   | `install.minimumReleaseAge`                                                                      |
| Min supported version   | `1.3.0` — first Bun release that ships `install.minimumReleaseAge`                               |
| Value form on disk      | Bare TOML integer (seconds) under an `[install]` table (e.g. `[install]\nminimumReleaseAge = 604800`) |
| Config file name        | `.bunfig.toml` (note the leading dot — it's a dotfile at the root of the config dir, not under a `bun/` subdirectory)  |
| Unit translation        | `format_value(days)` returns `str(days * 86_400)`. dry-age's `--days N` CLI maps to bun's seconds-on-disk representation. |

User-level config path, in order of precedence:

1. `$XDG_CONFIG_HOME/.bunfig.toml` if `XDG_CONFIG_HOME` is set and
   non-empty.
2. Otherwise: `~/.bunfig.toml`.

Same on every platform — bun's docs do not specify
platform-specific paths, and `Path.home()` resolves to `%USERPROFILE%`
on Windows, which is what bun reads there. The empty-string check on
`XDG_CONFIG_HOME` mirrors the existing fallthrough pattern in
`UvTool.config_path` and `PoetryTool.config_path`.

Bun's documentation states that `.bunfig.toml` may live at *either*
`$HOME/.bunfig.toml` or `$XDG_CONFIG_HOME/.bunfig.toml`. dry-age writes
to whichever location matches the user's current environment — if
`XDG_CONFIG_HOME` is set, that's the canonical location; otherwise
`$HOME` is.

## Architecture fit

The existing `Tool` ABC (`dry_age/tools/base.py`) is unchanged. The
shared decision-tree driver (`dry_age.apply.apply_tool`), the read-only
gatherer (`dry_age.status.gather_status`), the reporter
(`dry_age.report`), and the CLI (`dry_age.cli`) are all unchanged.

`Tool.setting_key` is consumed only as a display string in user-facing
messages, so the fact that bun's key splits on `.` into a table +
nested key is a private detail of `BunTool.read_current_value` /
`BunTool.write_value`. No protocol expansion needed.

The user-facing display shows the raw on-disk seconds value, e.g.
`install.minimumReleaseAge = '604800' in ~/.bunfig.toml`. This matches
the pattern already used by the other tools (display what's on disk
literally) and avoids divergence from the shared `current_value`
contract.

`_TAG_WIDTH` in `dry_age/report.py` is currently `8` (the length of
`[poetry]`). `[bun]` is 5 chars, so no widening is needed.

**Touched files:**

- `dry_age/tools/bun_tool.py` — new.
- `dry_age/tools/__init__.py` — import + append `BunTool()` to
  `REGISTRY`, add to `__all__`.
- `tests/tools/test_bun_tool.py` — new, mirrors
  `tests/tools/test_poetry_tool.py`.
- `README.md` — one row added to the supported-tools table; example
  output blocks gain a `[bun]` line.

Any existing tests that snapshot full-registry output (e.g.
`tests/test_cli.py`, `tests/test_report_text.py`,
`tests/test_report_json.py`) will need their fixtures or expected
outputs nudged to include the new fourth entry. Exact diffs belong in
the implementation plan, not this spec.

## `BunTool` implementation

### Class constants

```python
class BunTool(Tool):
    name: ClassVar[str] = "bun"
    min_supported_version: ClassVar[Version] = Version("1.3.0")
    setting_key: ClassVar[str] = "install.minimumReleaseAge"

    _SECONDS_PER_DAY: ClassVar[int] = 86_400
```

### `detect_version()`

`bun --version` prints just the version on a single line (e.g.
`1.3.0\n`) with no prefix. No regex needed:

```python
def detect_version(self) -> Version | None:
    proc = _process.run(["bun", "--version"])
    if proc is None or proc.returncode != 0:
        return None
    try:
        return Version(proc.stdout.strip())
    except InvalidVersion:
        return None
```

Same contract as the other tools:

- `None` when `run()` returns `None` (binary missing).
- `None` on non-zero exit.
- `None` if `Version(...)` raises `InvalidVersion`.

### `config_path()`

```python
def config_path(self) -> Path:
    xdg = os.environ.get("XDG_CONFIG_HOME")
    if xdg:
        return Path(xdg) / ".bunfig.toml"
    return Path.home() / ".bunfig.toml"
```

No platform branching. The empty-string check on `XDG_CONFIG_HOME`
matches the pattern used in `UvTool` and `PoetryTool`.

### `read_current_value()`

```python
def read_current_value(self) -> str | None:
    path = self.config_path()
    if not path.exists():
        return None
    doc = tomlkit.parse(path.read_text(encoding="utf-8"))
    install = doc.get("install")
    if install is None or not hasattr(install, "get"):
        return None
    value = install.get("minimumReleaseAge")
    return None if value is None else str(value)
```

- Returns `None` for missing file, missing `[install]` table, or
  missing `minimumReleaseAge` key. **Absence is never an exception** —
  same invariant as the rest of the protocol.
- `tomlkit.parse` raises on corrupt TOML; the driver converts the
  exception to `Result(status=ERROR, ...)`.
- A user-written top-level dotted key (`install.minimumReleaseAge = 604800`)
  is parsed by `tomlkit` as a nested document, so the same
  `doc.get("install")` lookup handles both on-disk layouts. This is the
  same behavior observed for `PoetryTool` against the `solver.min-release-age`
  dotted form.

### `format_value(days)`

```python
def format_value(self, days: int) -> str:
    return str(days * self._SECONDS_PER_DAY)
```

Days → seconds. Returns a base-10 digit string, safe for `int(...)`
in `write_value`. dry-age guarantees `days` is a positive integer (CLI
validation in `dry_age.cli`), so overflow is not a practical concern.

### `write_value(value)`

```python
def write_value(self, value: str) -> None:
    path = self.config_path()
    if path.exists():
        doc = tomlkit.parse(path.read_text(encoding="utf-8"))
    else:
        doc = tomlkit.document()
    install = doc.get("install")
    if install is None or not hasattr(install, "get"):
        install = tomlkit.table()
        doc["install"] = install
    install["minimumReleaseAge"] = int(value)
    write_text_atomic(path, tomlkit.dumps(doc))
```

- Creates the `[install]` table if absent; preserves other tables,
  keys, and comments via `tomlkit`.
- Writes the value as a TOML **integer**, not a string. `int(value)`
  is safe because `format_value` only ever returns a base-10 digit
  string.
- The top-level dotted layout (`install.minimumReleaseAge = N`)
  survives the round-trip: `doc.get("install")` returns a table view
  backed by the dotted key, and assigning into it preserves the
  original layout. Same behavior as `PoetryTool` for
  `solver.min-release-age`.

## Registry

```python
# dry_age/tools/__init__.py
from dry_age.tools.base import Tool
from dry_age.tools.bun_tool import BunTool
from dry_age.tools.npm_tool import NpmTool
from dry_age.tools.poetry_tool import PoetryTool
from dry_age.tools.uv_tool import UvTool

REGISTRY: list[Tool] = [UvTool(), NpmTool(), PoetryTool(), BunTool()]

__all__ = ["REGISTRY", "BunTool", "NpmTool", "PoetryTool", "Tool", "UvTool"]
```

Bun is appended last so the existing fixtures in `test_cli.py` /
`test_report_*.py` change in a single, localized way (new fourth row /
new fourth record) rather than reordering existing output.

## Testing strategy

`tests/tools/test_bun_tool.py` mirrors the structure of
`tests/tools/test_poetry_tool.py`. The full case list:

1. `test_detect_version_parses_bun_output` — stdout `"1.3.0\n"` →
   `Version("1.3.0")`.
2. `test_detect_version_returns_none_when_missing` — `fake_process.missing`.
3. `test_detect_version_returns_none_on_nonzero_exit` — `returncode=1`.
4. `test_detect_version_returns_none_on_unparsable_output` — e.g.
   stdout `"bun-1.3.0\n"` (with prefix that breaks `Version(...)`).
5. `test_config_path_default` — no `XDG_CONFIG_HOME` →
   `~/.bunfig.toml`.
6. `test_config_path_honors_xdg_config_home`.
7. `test_config_path_ignores_empty_xdg_config_home` — empty string
   falls through to `~/.bunfig.toml`.
8. `test_config_path_windows_default` — `sys.platform="win32"` with no
   `XDG_CONFIG_HOME` → `~/.bunfig.toml`. Pins the no-platform-branching
   behavior.
9. `test_read_current_value_returns_none_when_file_missing`.
10. `test_read_current_value_returns_none_when_install_table_missing` —
    file has `[run]\nbun = "1.3.0"\n` but no `[install]`.
11. `test_read_current_value_returns_none_when_key_missing` — file has
    `[install]\nother = true\n`.
12. `test_read_current_value_returns_string_from_table_form` —
    `[install]\nminimumReleaseAge = 604800\n` → `"604800"`.
13. `test_read_current_value_returns_string_from_dotted_form` —
    top-level `install.minimumReleaseAge = 604800` → `"604800"`. Pins
    the cross-layout invariant.
14. `test_format_value_converts_days_to_seconds` — `format_value(7) == "604800"`,
    `format_value(1) == "86400"`.
15. `test_write_value_creates_file` — config dir doesn't exist; after
    `write_value("604800")` the file contains an `[install]` table
    with `minimumReleaseAge = 604800`.
16. `test_write_value_preserves_other_tables_and_comments` —
    pre-existing `# top comment\n[run]\nbun = "1.3.0"\n` is intact and
    `minimumReleaseAge = 604800` is added under a new `[install]`
    table.
17. `test_write_value_updates_existing_table_form_in_place` — file has
    `[install]\nminimumReleaseAge = 1209600\n` → after
    `write_value("604800")` the table form is preserved, no duplicate
    keys, value is `604800`.
18. `test_write_value_preserves_top_level_dotted_form` — file has
    `install.minimumReleaseAge = 1209600` (no `[install]` table) →
    after `write_value("604800")` the dotted layout survives and the
    value is `604800`.
19. `test_write_value_writes_integer_not_string` — read raw bytes,
    assert `minimumReleaseAge = 604800` appears (not
    `minimumReleaseAge = "604800"`). Pins the integer contract.
20. `test_min_supported_version_attribute` — class constants are what
    we say they are (`name == "bun"`,
    `min_supported_version == Version("1.3.0")`,
    `setting_key == "install.minimumReleaseAge"`).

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
| bun  | `install.minimumReleaseAge` | `1.3.0` | integer seconds (days × 86400) | `~/.bunfig.toml` (honors `XDG_CONFIG_HOME`) |
```

The two example output blocks (`status` and `apply`) gain a `[bun]`
line so they stay synchronized with reality. Sample line:

```
[bun]    v1.3.0 install.minimumReleaseAge = '604800' in /home/jens/.bunfig.toml
```

## Out of scope (v1)

- **Per-project `bunfig.toml` writes.** dry-age sets *user-level*
  policy only — same boundary as the existing uv / npm / poetry
  implementations.
- **`install.minimumReleaseAgeExcludes`** — bun's per-package
  exclusion list, parallel to uv's `exclude-newer-package` and
  poetry's `min-release-age-exclude`. Not exposed, same as the others.
- **Pre-1.3.0 backport** — versions below 1.3.0 produce
  `UPGRADE_REQUIRED`, matching the uv / npm / poetry pattern.
- **Sub-day granularity** — the dry-age CLI is `--days N` (positive
  integer); we do not surface bun's finer-grained seconds capability.
  A user who wants e.g. a 12-hour cooldown can still write
  `minimumReleaseAge = 43200` directly into `.bunfig.toml`; dry-age
  treats that as a pre-existing value and respects the
  `--force`-to-overwrite rule like any other.
- **Removing or unsetting the key** — still a project-wide non-goal.
