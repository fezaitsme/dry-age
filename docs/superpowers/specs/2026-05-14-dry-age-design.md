# dry-age — Design

**Date:** 2026-05-14
**Status:** Approved (pending user review of this written spec)

## Purpose

`dry-age` is a cross-platform CLI that sets a minimum-package-age policy on
supported package managers. For each supported tool installed on the machine,
it writes the tool's "minimum release age" setting in the user-level config
file, so newly published versions of dependencies are not installed until they
have been public for at least N days. This is a low-cost mitigation against
supply-chain attacks that depend on rapid uptake of newly published malicious
versions.

The v1 surface supports two tools:

- **uv** — Python package manager (Astral).
- **npm** — Node.js package manager.

The project is structured so additional tools (pnpm, yarn, pip, poetry, …)
can be added later without changing the CLI or driver code.

## Supported tools — concrete keys, versions, paths

| Tool | Setting key       | Min tool version | Value form on disk           | User config path (Linux/macOS)    | User config path (Windows)            |
| ---- | ----------------- | ---------------- | ---------------------------- | --------------------------------- | -------------------------------------- |
| uv   | `exclude-newer`   | `0.7.0`*         | duration string, e.g. `"7 days"` | `~/.config/uv/uv.toml`        | `%APPDATA%\uv\uv.toml`                 |
| npm  | `min-release-age` | `11.10.0`        | bare integer, e.g. `7`       | `~/.npmrc` (from `npm config get userconfig`) | `%USERPROFILE%\.npmrc` (from `npm config get userconfig`) |

\* The uv minimum is a placeholder. The first uv version to accept relative
duration strings in `exclude-newer` must be verified against the upstream
`astral-sh/uv` changelog during implementation and the constant updated.

The "user config" scope is the one `npm config set` writes to by default
and the one uv documents for user-level defaults. Machine-wide / "global"
config (requires elevated permissions) is **out of scope** for v1.

## CLI surface

Two subcommands. `dry-age` with no args prints help. Argparse handles parsing.

### `dry-age status`

```
dry-age status [--tools uv,npm] [--json]
```

Read-only. For each selected tool, reports detected binary version, resolved
config-file path, and current value of the minimum-age key. Exits `0`
regardless of what is or is not configured.

### `dry-age apply`

```
dry-age apply --days N [--tools uv,npm] [--force] [--dry-run] [--json]
```

For each selected tool, runs the decision tree:

1. Detect installation + version (`tool --version`).
2. If binary is missing → `NOT_INSTALLED`. Skip.
3. If installed version `< min_supported_version` → `UPGRADE_REQUIRED`.
   Emit "upgrade to `X.Y.Z`+ to enable this feature." Skip.
4. Resolve user-level config file path (creating parent directories if
   needed when we eventually write).
5. Read the current value of the setting.
   - Missing → write new value. `OK`.
   - Present and equal to target string → no-op. `NO_OP`.
   - Present and different from target string → leave alone. `BLOCKED`.
     Message tells the user to re-run with `--force` to overwrite.
6. With `--force`, step 5's `BLOCKED` branch becomes a write (`OK`).
7. With `--dry-run`, no file is written but the same status/message is
   produced (e.g., "would write `exclude-newer = "7 days"`").

### Flags

- `--tools` — comma-separated list of tool names from the registry. Default
  is all registered tools. Unknown tool names are a usage error (exit 2).
- `--days N` — required for `apply`; must be a positive integer. Zero or
  negative is a usage error.
- `--force` — overwrite an existing differing value.
- `--dry-run` — perform every step except the actual file write.
- `--json` — emit `{"tools": [<Result>, ...]}` JSON instead of text.

### Exit codes

- `0` — every selected tool ended in `OK`, `NO_OP`, `BLOCKED`,
  `UPGRADE_REQUIRED`, or `NOT_INSTALLED`. These are all informational
  outcomes; dry-age itself succeeded.
- `1` — at least one tool ended in `ERROR` (an unexpected exception, e.g.
  permission denied, corrupt TOML).
- `2` — CLI usage error (bad `--days`, unknown tool, etc.). Provided by
  argparse.

The deliberate consequence: dry-age is safe to run on a machine that only
has one of the supported tools. The other being absent is not a failure.

## Architecture

A protocol-based design (Approach A from brainstorming): every tool
implements a small abstract base class; one shared driver runs the
decision tree against any implementation.

### Module layout

```
dry_age/
├── __init__.py
├── __main__.py              # enables `python -m dry_age`
├── cli.py                   # argparse, subcommand dispatch, exit codes
├── apply.py                 # shared decision-tree driver (apply_tool)
├── status.py                # shared status-gathering driver
├── result.py                # Status enum + Result dataclass
├── report.py                # render_text, render_json
├── process.py               # run() wrapper around subprocess + shutil.which
├── atomic_write.py          # write_text_atomic
└── tools/
    ├── __init__.py          # REGISTRY: list[Tool]
    ├── base.py              # Tool ABC
    ├── uv_tool.py           # UvTool
    └── npm_tool.py          # NpmTool

tests/
├── conftest.py              # fake_process fixture
├── test_cli.py
├── test_apply.py
├── test_status.py
├── test_report_text.py
├── test_report_json.py
├── test_process.py
├── test_atomic_write.py
├── test_uv_tool.py
└── test_npm_tool.py
```

### The `Tool` protocol (`dry_age/tools/base.py`)

```python
class Tool(ABC):
    name: ClassVar[str]                       # "uv", "npm"
    min_supported_version: ClassVar[Version]  # parsed via packaging.version
    setting_key: ClassVar[str]                # "exclude-newer", "min-release-age"

    @abstractmethod
    def detect_version(self) -> Version | None:
        """Return None when the binary isn't on PATH; never raises for absence."""

    @abstractmethod
    def config_path(self) -> Path:
        """User-level config path. May not exist yet."""

    @abstractmethod
    def read_current_value(self) -> str | None:
        """Raw string value as stored, or None if unset or file missing.
        Never raises for absence; raises only on corrupt or unreadable files."""

    @abstractmethod
    def format_value(self, days: int) -> str:
        """Convert days to the tool's on-disk representation."""

    @abstractmethod
    def write_value(self, value: str) -> None:
        """Persist value to config_path(), creating file/dirs if needed.
        Preserves surrounding content (comments, other keys). Raises on I/O
        or parse failure; the driver converts exceptions into ERROR results."""
```

**Invariants enforced by the protocol:**

1. *Absence is never an exception.* Missing binary, missing file, missing
   key all return `None`. Exceptions are reserved for things that should
   work and didn't (corrupt TOML, permission denied, etc.).
2. *The driver is shared.* `apply_tool(tool, days, *, force, dry_run) ->
   Result` lives in `dry_age/apply.py`; the protocol methods are the only
   per-tool variation. The decision tree (NOT_INSTALLED / UPGRADE_REQUIRED
   / NO_OP / BLOCKED / OK / ERROR) lives in one place and is tested once
   against an in-memory `FakeTool`.
3. *Comparison is string-equality.* The driver formats the target value
   via `format_value(days)` and compares to `read_current_value()` as a
   string. A user-written value that matches the canonical form is a
   `NO_OP`; a different form (e.g. an RFC 3339 timestamp in `uv.toml`)
   becomes `BLOCKED` — we don't silently rewrite an explicit choice the
   user made.

### `UvTool` (`dry_age/tools/uv_tool.py`)

- **`detect_version()`** — `run(["uv", "--version"])`. Parse stdout like
  `uv 0.10.8 (a1b2c3d 2026-03-03)`. Return `Version("0.10.8")`.
  Return `None` on `which()` miss or non-zero exit.
- **`min_supported_version`** — pinned to the first uv release that
  accepts relative duration strings. Placeholder `Version("0.7.0")`;
  verified against the upstream changelog during implementation.
- **`setting_key`** — `"exclude-newer"`.
- **`config_path()`** — `Path(os.environ["APPDATA"]) / "uv" / "uv.toml"`
  on Windows; `Path.home() / ".config" / "uv" / "uv.toml"` otherwise.
- **`read_current_value()`** — if file missing, return `None`. Else
  `tomlkit.parse(text)` and return `doc.get("exclude-newer")` as `str`.
  Missing key → `None`.
- **`format_value(days)`** — `f"{days} days"`. Always plural. uv accepts
  `"1 days"` per the docs; no singular/plural switching.
- **`write_value(value)`** — load existing TOML (or empty `tomlkit`
  document if file missing), set `doc["exclude-newer"] = value`, write
  atomically via `write_text_atomic`. Comments and other keys preserved
  by `tomlkit`.

### `NpmTool` (`dry_age/tools/npm_tool.py`)

- **`detect_version()`** — `run(["npm", "--version"])` → stdout is
  `11.10.0\n`. Same `None`-on-absence rule as uv.
- **`min_supported_version`** — `Version("11.10.0")` (confirmed; npm CLI
  11.10.0, Feb 2026).
- **`setting_key`** — `"min-release-age"`.
- **`config_path()`** — `run(["npm", "config", "get", "userconfig"])`,
  parse stdout (single path on one line) into a `Path`. Cached after
  first call. Letting npm tell us the location respects
  `NPM_CONFIG_USERCONFIG` and per-platform quirks without our involvement.
- **`read_current_value()`** — small custom parser (~20 LOC) for the
  npmrc INI-like format: ignore blank lines and `;`/`#` comments, split
  `key = value` (or `key=value`), strip surrounding whitespace, return
  the RHS of `min-release-age` or `None`.
- **`format_value(days)`** — `str(days)`. npm wants a bare integer.
- **`write_value(value)`** — read the file (or treat as empty), scan for
  an existing uncommented `min-release-age` line. If found, replace its
  RHS in place, preserving leading whitespace and any trailing comment.
  If not, append `min-release-age={value}\n`. Write atomically. Other
  lines, comments, and ordering preserved.

### Cross-cutting helpers

**`dry_age/process.py`**

```python
def run(cmd: list[str]) -> CompletedProcess[str] | None:
    resolved = shutil.which(cmd[0])
    if resolved is None:
        return None
    return subprocess.run(
        [resolved, *cmd[1:]],
        capture_output=True, text=True, check=False,
    )
```

`shutil.which` is critical on Windows: `npm` is `npm.cmd`, and a plain
`subprocess.run(["npm", ...])` fails with `FileNotFoundError` unless
`shell=True`. `which` honors `PATHEXT` and returns the full resolved
path. This is the single seam tests monkeypatch.

**`dry_age/atomic_write.py`**

```python
def write_text_atomic(target: Path, content: str) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=f".{target.name}.", dir=target.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(content)
        os.replace(tmp, target)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
```

`os.replace` is cross-platform when source and destination are on the
same volume — hence the temp file in `target.parent`. The
`newline="\n"` argument here means *no newline translation on write*
(Python writes the string verbatim); it is not "force LF". For files
created from scratch we generate `\n`-only content, which both npm and
uv accept on Windows. For `.npmrc` round-trips, `NpmTool.write_value`
reads the existing file with `newline=""` (Python preserves whatever
line endings are present), splices the new key into that text, and
passes the resulting string to `write_text_atomic` — so CRLFs in a
pre-existing Windows-edited `.npmrc` survive the round-trip unchanged.

### `Result` and reporting

```python
class Status(StrEnum):
    OK            = "ok"
    NO_OP         = "no_op"
    BLOCKED       = "blocked"
    UPGRADE_REQUIRED = "upgrade_required"
    NOT_INSTALLED = "not_installed"
    ERROR         = "error"

@dataclass(frozen=True, slots=True)
class Result:
    tool: str
    status: Status
    detected_version: str | None
    min_version: str
    config_path: str | None
    current_value: str | None
    target_value: str | None
    message: str
```

- `render_text(results) -> str` produces output like:
  ```
  [uv]  v0.10.8 → exclude-newer = "7 days" written to ~/.config/uv/uv.toml
  [npm] v11.10.0 → min-release-age already 7, unchanged
  ```
  No emoji, no color unless explicitly requested later.
- `render_json(results) -> str` produces `{"tools": [<Result-as-dict>]}`.
  Forward-compatible: adding fields later is non-breaking.
- Exit-code derivation lives in `cli.py`, not the reporter.

## Cross-platform behavior

The OS surface is narrow:

1. **uv config path** — one `if sys.platform == "win32":` branch in
   `UvTool.config_path()`. The npm path is supplied by npm itself, so no
   platform branch needed there.
2. **Binary invocation** — funneled through `process.run`, which uses
   `shutil.which` to resolve `npm`/`uv` correctly on Windows.
3. **Atomic writes** — `os.replace` works on both POSIX and Windows when
   source and destination share a volume; `atomic_write` always places
   the temp file in the destination's parent.

Everything else is portable `pathlib` / stdlib code. CI matrix
(Linux + Windows) is worth doing eventually but is not required for
correctness — the platform-aware surface is small enough to verify by
code review and is unit-tested by parametrizing `sys.platform` and
`os.environ` in `test_uv_tool.py`.

## Dependencies

Runtime:

- `tomlkit>=0.13` — TOML read/write that preserves comments and
  formatting. Stdlib `tomllib` is read-only.
- `packaging>=24` — `packaging.version.Version` for correct PEP-440 /
  semver comparison. String comparison and naive tuple-split both have
  edge cases this avoids.

Dev (already present):

- `pytest`, `ruff`, `pyright`, `poethepoet`.

`pyproject.toml` also gets a console script entry:

```toml
[project.scripts]
dry-age = "dry_age.cli:main"
```

## Testing strategy

- **Pure-function tests** for `report`, `result`, version parsing.
  Fast, no fixtures.
- **Integration tests for each `Tool`** using `tmp_path` to read/write
  real `uv.toml` / `.npmrc` files. No mocking of file I/O.
- **`fake_process` fixture** in `tests/conftest.py` monkeypatches
  `dry_age.process.run` to return scripted `CompletedProcess` values
  keyed by argv. Every test that needs "npm reports version X" or "uv
  is missing" goes through that fixture. No real subprocess calls in
  the suite.
- **Decision-tree tests in `test_apply.py`** use an in-memory `FakeTool`
  subclass to exercise every `Status` branch under every flag
  combination (`force` × `dry_run`). The shared driver is tested once
  against the fake rather than once per real tool.
- **Cross-platform path tests** parametrize `sys.platform` and
  `os.environ["APPDATA"]` for `UvTool.config_path()`.
- **TDD discipline:** failing test first, then code. `uv run poe check`
  (ruff + pyright + pytest) must pass before any commit.

## Out of scope (v1)

These are deliberate non-goals. Each is implementable later without
re-architecting:

- pnpm, yarn, pip, poetry support. The registry is designed to accept
  them; not implemented now.
- `dry-age unset` / removing the setting.
- Reading a dry-age-owned config file (the value always comes from
  `--days`).
- Colored output, progress spinners, log levels.
- Machine-wide / `--scope=global` config writing.
- A `--config-path` override flag.
- Per-package overrides (uv has `exclude-newer-package`; not exposed).
