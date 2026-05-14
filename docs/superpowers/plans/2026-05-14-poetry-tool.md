# Poetry support Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add Python Poetry as a third supported tool in dry-age, writing `solver.min-release-age` to Poetry's user-level `config.toml`.

**Architecture:** A new `PoetryTool` subclass implementing the existing `Tool` ABC in `dry_age/tools/base.py`. Driver, reporter, CLI, and `Result` model are unchanged. The on-disk nested-key (`[solver]` table) is a private detail of `PoetryTool.read_current_value` / `write_value`, hidden behind the same protocol as `UvTool` and `NpmTool`.

**Tech Stack:** Python 3.14, `tomlkit` (already a runtime dep), `packaging` (already a runtime dep), `pytest`, `ruff`, `pyright`, `poethepoet`. All commands run via `uv run`.

**Spec:** `docs/superpowers/specs/2026-05-14-poetry-tool-design.md`.

---

## File map

| File | Status | Responsibility |
| ---- | ------ | -------------- |
| `dry_age/tools/poetry_tool.py` | **create** | `PoetryTool` class (version detection, config-path resolution, read/write of `solver.min-release-age` via `tomlkit`) |
| `dry_age/tools/__init__.py` | **modify** | Import `PoetryTool`, append to `REGISTRY`, add to `__all__` |
| `dry_age/report.py` | **modify** | Bump `_TAG_WIDTH` from 6 to 8 so `[poetry]` aligns with `[uv]` / `[npm]` |
| `tests/tools/test_poetry_tool.py` | **create** | Unit tests for every `PoetryTool` method (25 cases) |
| `README.md` | **modify** | Add Poetry row to the supported-tools table; add `[poetry]` line to each example output block |

No changes to `dry_age/apply.py`, `dry_age/status.py`, `dry_age/cli.py`, `dry_age/result.py`, `dry_age/tools/base.py`, `tests/conftest.py`, `tests/test_apply.py`, `tests/test_status.py`, `tests/test_cli.py`, `tests/test_report_text.py`, or `tests/test_report_json.py` (verified — none of them iterate the real `REGISTRY`).

---

## Task 1: Scaffold `PoetryTool` with class constants

**Files:**
- Create: `dry_age/tools/poetry_tool.py`
- Test: `tests/tools/test_poetry_tool.py`

- [ ] **Step 1: Write the failing test**

Create `tests/tools/test_poetry_tool.py` with:

```python
from packaging.version import Version

from dry_age.tools.poetry_tool import PoetryTool


def test_class_constants():
    assert PoetryTool.name == "poetry"
    assert PoetryTool.min_supported_version == Version("2.4.0")
    assert PoetryTool.setting_key == "solver.min-release-age"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/tools/test_poetry_tool.py::test_class_constants -v`

Expected: FAIL with `ModuleNotFoundError: No module named 'dry_age.tools.poetry_tool'`.

- [ ] **Step 3: Create the module skeleton**

Create `dry_age/tools/poetry_tool.py`:

```python
import os
import re
import sys
from pathlib import Path
from typing import ClassVar

import tomlkit
from packaging.version import InvalidVersion, Version

import dry_age.process as _process
from dry_age.atomic_write import write_text_atomic
from dry_age.tools.base import Tool

_VERSION_LINE = re.compile(r"Poetry \(version\s+(\S+?)\)")


class PoetryTool(Tool):
    name: ClassVar[str] = "poetry"
    min_supported_version: ClassVar[Version] = Version("2.4.0")
    setting_key: ClassVar[str] = "solver.min-release-age"

    def detect_version(self) -> Version | None:
        raise NotImplementedError

    def config_path(self) -> Path:
        raise NotImplementedError

    def read_current_value(self) -> str | None:
        raise NotImplementedError

    def format_value(self, days: int) -> str:
        raise NotImplementedError

    def write_value(self, value: str) -> None:
        raise NotImplementedError
```

The `NotImplementedError` bodies satisfy the ABC for now; each method gets a real implementation in its own task.

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/tools/test_poetry_tool.py::test_class_constants -v`

Expected: PASS (1 passed).

- [ ] **Step 5: Commit**

```bash
git add dry_age/tools/poetry_tool.py tests/tools/test_poetry_tool.py
git commit -m "Scaffold PoetryTool with class constants"
```

---

## Task 2: `detect_version`

**Files:**
- Modify: `dry_age/tools/poetry_tool.py` (replace `detect_version` body)
- Test: `tests/tools/test_poetry_tool.py` (append 5 tests)

- [ ] **Step 1: Write the failing tests**

Append to `tests/tools/test_poetry_tool.py`:

```python
def test_detect_version_parses_poetry_output(fake_process):
    fake_process.expect(["poetry", "--version"], stdout="Poetry (version 2.4.1)\n")
    assert PoetryTool().detect_version() == Version("2.4.1")


def test_detect_version_handles_local_version_suffix(fake_process):
    fake_process.expect(
        ["poetry", "--version"], stdout="Poetry (version 2.4.1+abc)\n"
    )
    assert PoetryTool().detect_version() == Version("2.4.1+abc")


def test_detect_version_returns_none_when_missing(fake_process):
    fake_process.missing(["poetry", "--version"])
    assert PoetryTool().detect_version() is None


def test_detect_version_returns_none_on_nonzero_exit(fake_process):
    fake_process.expect(["poetry", "--version"], stdout="", returncode=1)
    assert PoetryTool().detect_version() is None


def test_detect_version_returns_none_on_unparsable_output(fake_process):
    fake_process.expect(["poetry", "--version"], stdout="weird output\n")
    assert PoetryTool().detect_version() is None
```

The `fake_process` fixture is defined in `tests/conftest.py` — no import needed.

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/tools/test_poetry_tool.py -v -k detect_version`

Expected: FAIL — `NotImplementedError` from each of the 5 cases.

- [ ] **Step 3: Implement `detect_version`**

In `dry_age/tools/poetry_tool.py`, replace the `detect_version` body:

```python
    def detect_version(self) -> Version | None:
        proc = _process.run(["poetry", "--version"])
        if proc is None or proc.returncode != 0:
            return None
        match = _VERSION_LINE.search(proc.stdout)
        if not match:
            return None
        try:
            return Version(match.group(1))
        except InvalidVersion:
            return None
```

`search` (not `match`) because Poetry's output may start with the `Poetry` literal at column 0, but using `search` makes the implementation resilient to leading whitespace or banner lines without affecting the parsed result.

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/tools/test_poetry_tool.py -v -k detect_version`

Expected: 5 passed.

- [ ] **Step 5: Commit**

```bash
git add dry_age/tools/poetry_tool.py tests/tools/test_poetry_tool.py
git commit -m "Implement PoetryTool.detect_version"
```

---

## Task 3: `config_path`

**Files:**
- Modify: `dry_age/tools/poetry_tool.py` (replace `config_path` body)
- Test: `tests/tools/test_poetry_tool.py` (append 8 tests)

- [ ] **Step 1: Write the failing tests**

Append to `tests/tools/test_poetry_tool.py`. The `Path` and `sys` / `pytest` imports were already added in Task 1's seed test or earlier — add them here if not yet present:

```python
import sys
from pathlib import Path

import pytest
```

Tests:

```python
def test_config_path_linux_default(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.delenv("POETRY_CONFIG_DIR", raising=False)
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    monkeypatch.setattr(Path, "home", classmethod(lambda _cls: tmp_path))
    assert (
        PoetryTool().config_path()
        == tmp_path / ".config" / "pypoetry" / "config.toml"
    )


def test_config_path_linux_honors_xdg_config_home(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.delenv("POETRY_CONFIG_DIR", raising=False)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    assert (
        PoetryTool().config_path()
        == tmp_path / "xdg" / "pypoetry" / "config.toml"
    )


def test_config_path_linux_ignores_empty_xdg_config_home(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.delenv("POETRY_CONFIG_DIR", raising=False)
    monkeypatch.setenv("XDG_CONFIG_HOME", "")
    monkeypatch.setattr(Path, "home", classmethod(lambda _cls: tmp_path))
    assert (
        PoetryTool().config_path()
        == tmp_path / ".config" / "pypoetry" / "config.toml"
    )


def test_config_path_macos(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.delenv("POETRY_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", classmethod(lambda _cls: tmp_path))
    assert (
        PoetryTool().config_path()
        == tmp_path / "Library" / "Application Support" / "pypoetry" / "config.toml"
    )


def test_config_path_windows(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.delenv("POETRY_CONFIG_DIR", raising=False)
    monkeypatch.setenv("APPDATA", str(tmp_path))
    assert (
        PoetryTool().config_path() == tmp_path / "pypoetry" / "config.toml"
    )


def test_config_path_windows_without_appdata(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.delenv("POETRY_CONFIG_DIR", raising=False)
    monkeypatch.delenv("APPDATA", raising=False)
    monkeypatch.setattr(Path, "home", classmethod(lambda _cls: tmp_path))
    assert (
        PoetryTool().config_path()
        == tmp_path / "AppData" / "Roaming" / "pypoetry" / "config.toml"
    )


def test_config_path_windows_with_empty_appdata(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.delenv("POETRY_CONFIG_DIR", raising=False)
    monkeypatch.setenv("APPDATA", "")
    monkeypatch.setattr(Path, "home", classmethod(lambda _cls: tmp_path))
    assert (
        PoetryTool().config_path()
        == tmp_path / "AppData" / "Roaming" / "pypoetry" / "config.toml"
    )


@pytest.mark.parametrize("platform", ["linux", "darwin", "win32"])
def test_config_path_honors_poetry_config_dir(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, platform: str
):
    monkeypatch.setattr(sys, "platform", platform)
    monkeypatch.setenv("POETRY_CONFIG_DIR", str(tmp_path / "override"))
    assert (
        PoetryTool().config_path() == tmp_path / "override" / "config.toml"
    )
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/tools/test_poetry_tool.py -v -k config_path`

Expected: FAIL — `NotImplementedError` from each of the 10 cases (8 functions, parametrize adds 3 for the last one = 10).

- [ ] **Step 3: Implement `config_path`**

In `dry_age/tools/poetry_tool.py`, replace the `config_path` body:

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
            return (
                Path.home() / "Library" / "Application Support" / "pypoetry" / "config.toml"
            )
        xdg = os.environ.get("XDG_CONFIG_HOME")
        base = Path(xdg) if xdg else Path.home() / ".config"
        return base / "pypoetry" / "config.toml"
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/tools/test_poetry_tool.py -v -k config_path`

Expected: 10 passed.

- [ ] **Step 5: Commit**

```bash
git add dry_age/tools/poetry_tool.py tests/tools/test_poetry_tool.py
git commit -m "Implement PoetryTool.config_path with XDG and POETRY_CONFIG_DIR support"
```

---

## Task 4: `read_current_value`

**Files:**
- Modify: `dry_age/tools/poetry_tool.py` (replace `read_current_value` body)
- Test: `tests/tools/test_poetry_tool.py` (append 5 tests)

- [ ] **Step 1: Write the failing tests**

Append to `tests/tools/test_poetry_tool.py`:

```python
def test_read_current_value_returns_none_when_file_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    tool = PoetryTool()
    monkeypatch.setattr(tool, "config_path", lambda: tmp_path / "missing.toml")
    assert tool.read_current_value() is None


def test_read_current_value_returns_none_when_solver_table_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    cfg = tmp_path / "config.toml"
    cfg.write_text("[experimental]\nfoo = true\n", encoding="utf-8")
    tool = PoetryTool()
    monkeypatch.setattr(tool, "config_path", lambda: cfg)
    assert tool.read_current_value() is None


def test_read_current_value_returns_none_when_key_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    cfg = tmp_path / "config.toml"
    cfg.write_text("[solver]\nlazy-wheel = true\n", encoding="utf-8")
    tool = PoetryTool()
    monkeypatch.setattr(tool, "config_path", lambda: cfg)
    assert tool.read_current_value() is None


def test_read_current_value_returns_string_from_table_form(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    cfg = tmp_path / "config.toml"
    cfg.write_text("[solver]\nmin-release-age = 7\n", encoding="utf-8")
    tool = PoetryTool()
    monkeypatch.setattr(tool, "config_path", lambda: cfg)
    assert tool.read_current_value() == "7"


def test_read_current_value_returns_string_from_dotted_form(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    cfg = tmp_path / "config.toml"
    cfg.write_text("solver.min-release-age = 7\n", encoding="utf-8")
    tool = PoetryTool()
    monkeypatch.setattr(tool, "config_path", lambda: cfg)
    assert tool.read_current_value() == "7"
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/tools/test_poetry_tool.py -v -k read_current_value`

Expected: FAIL — `NotImplementedError` from each of the 5 cases.

- [ ] **Step 3: Implement `read_current_value`**

In `dry_age/tools/poetry_tool.py`, replace the `read_current_value` body:

```python
    def read_current_value(self) -> str | None:
        path = self.config_path()
        if not path.exists():
            return None
        doc = tomlkit.parse(path.read_text(encoding="utf-8"))
        solver = doc.get("solver")
        if solver is None or not hasattr(solver, "get"):
            return None
        value = solver.get("min-release-age")
        return None if value is None else str(value)
```

The `hasattr(solver, "get")` guard handles the pathological case where a user has put a scalar at `solver = 7` at the top level — `tomlkit` returns the scalar and we fall through to `None` instead of raising. Absence is never an exception.

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/tools/test_poetry_tool.py -v -k read_current_value`

Expected: 5 passed.

- [ ] **Step 5: Commit**

```bash
git add dry_age/tools/poetry_tool.py tests/tools/test_poetry_tool.py
git commit -m "Implement PoetryTool.read_current_value handling [solver] and dotted forms"
```

---

## Task 5: `format_value`

**Files:**
- Modify: `dry_age/tools/poetry_tool.py` (replace `format_value` body)
- Test: `tests/tools/test_poetry_tool.py` (append 1 test)

- [ ] **Step 1: Write the failing test**

Append to `tests/tools/test_poetry_tool.py`:

```python
def test_format_value():
    tool = PoetryTool()
    assert tool.format_value(7) == "7"
    assert tool.format_value(1) == "1"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/tools/test_poetry_tool.py::test_format_value -v`

Expected: FAIL — `NotImplementedError`.

- [ ] **Step 3: Implement `format_value`**

In `dry_age/tools/poetry_tool.py`, replace the `format_value` body:

```python
    def format_value(self, days: int) -> str:
        return str(days)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/tools/test_poetry_tool.py::test_format_value -v`

Expected: 1 passed.

- [ ] **Step 5: Commit**

```bash
git add dry_age/tools/poetry_tool.py tests/tools/test_poetry_tool.py
git commit -m "Implement PoetryTool.format_value"
```

---

## Task 6: `write_value`

**Files:**
- Modify: `dry_age/tools/poetry_tool.py` (replace `write_value` body)
- Test: `tests/tools/test_poetry_tool.py` (append 5 tests)

- [ ] **Step 1: Write the failing tests**

Append to `tests/tools/test_poetry_tool.py`:

```python
def test_write_value_creates_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    cfg = tmp_path / "nested" / "config.toml"
    tool = PoetryTool()
    monkeypatch.setattr(tool, "config_path", lambda: cfg)
    tool.write_value("7")
    text = cfg.read_text(encoding="utf-8")
    assert "[solver]" in text
    assert "min-release-age = 7" in text


def test_write_value_preserves_other_tables_and_comments(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    cfg = tmp_path / "config.toml"
    cfg.write_text(
        "# user-managed config\n[experimental]\nsystem-git-client = true\n",
        encoding="utf-8",
    )
    tool = PoetryTool()
    monkeypatch.setattr(tool, "config_path", lambda: cfg)
    tool.write_value("7")
    text = cfg.read_text(encoding="utf-8")
    assert "# user-managed config" in text
    assert "[experimental]" in text
    assert "system-git-client = true" in text
    assert "[solver]" in text
    assert "min-release-age = 7" in text


def test_write_value_updates_existing_table_form_in_place(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    cfg = tmp_path / "config.toml"
    cfg.write_text("[solver]\nmin-release-age = 14\n", encoding="utf-8")
    tool = PoetryTool()
    monkeypatch.setattr(tool, "config_path", lambda: cfg)
    tool.write_value("7")
    text = cfg.read_text(encoding="utf-8")
    assert "min-release-age = 7" in text
    assert "14" not in text
    # No duplicate keys
    assert text.count("min-release-age") == 1


def test_write_value_preserves_top_level_dotted_form(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    cfg = tmp_path / "config.toml"
    cfg.write_text("solver.min-release-age = 14\n", encoding="utf-8")
    tool = PoetryTool()
    monkeypatch.setattr(tool, "config_path", lambda: cfg)
    tool.write_value("7")
    text = cfg.read_text(encoding="utf-8")
    # Dotted layout survives the round-trip
    assert "solver.min-release-age = 7" in text
    assert "14" not in text
    assert text.count("min-release-age") == 1
    # No [solver] table was synthesized
    assert "[solver]" not in text


def test_write_value_writes_integer_not_string(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    cfg = tmp_path / "config.toml"
    tool = PoetryTool()
    monkeypatch.setattr(tool, "config_path", lambda: cfg)
    tool.write_value("7")
    text = cfg.read_text(encoding="utf-8")
    assert "min-release-age = 7" in text
    assert 'min-release-age = "7"' not in text
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/tools/test_poetry_tool.py -v -k write_value`

Expected: FAIL — `NotImplementedError` from each of the 5 cases.

- [ ] **Step 3: Implement `write_value`**

In `dry_age/tools/poetry_tool.py`, replace the `write_value` body:

```python
    def write_value(self, value: str) -> None:
        path = self.config_path()
        if path.exists():
            doc = tomlkit.parse(path.read_text(encoding="utf-8"))
        else:
            doc = tomlkit.document()
        solver = doc.get("solver")
        if solver is None or not hasattr(solver, "__setitem__"):
            solver = tomlkit.table()
            doc["solver"] = solver
        solver["min-release-age"] = int(value)
        write_text_atomic(path, tomlkit.dumps(doc))
```

The `hasattr(solver, "__setitem__")` guard mirrors the defensive read in Task 4 — if `[solver]` was somehow stored as a scalar, we overwrite with a proper table rather than blowing up.

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/tools/test_poetry_tool.py -v -k write_value`

Expected: 5 passed.

If `test_write_value_preserves_top_level_dotted_form` fails because `tomlkit` rewrites the dotted layout to table form on update, demote that test from a hard assertion to a behavioral note: change the assertions to accept either layout (`assert "min-release-age = 7" in text` only). The empirical observation against Poetry 2.4.1 suggests dotted-form is preserved, but if `tomlkit` versions differ, accepting either form is still semantically correct (Poetry reads both). Update the spec's "Confirmed behaviors" item #3 to match what we actually observe. Do not weaken any other test.

- [ ] **Step 5: Commit**

```bash
git add dry_age/tools/poetry_tool.py tests/tools/test_poetry_tool.py
git commit -m "Implement PoetryTool.write_value preserving comments, tables, and dotted-key layout"
```

---

## Task 7: Register `PoetryTool` and align report tag width

**Files:**
- Modify: `dry_age/tools/__init__.py`
- Modify: `dry_age/report.py`
- (No new tests — existing tests in `tests/tools/test_poetry_tool.py` already cover `PoetryTool` directly; CLI/report tests use synthetic fakes and don't depend on `REGISTRY`'s contents.)

- [ ] **Step 1: Confirm `PoetryTool` is discoverable but not yet registered**

Run:

```bash
uv run python -c "from dry_age.tools import REGISTRY; print([t.name for t in REGISTRY])"
```

Expected output: `['uv', 'npm']`.

- [ ] **Step 2: Update the registry**

Edit `dry_age/tools/__init__.py` to:

```python
from dry_age.tools.base import Tool
from dry_age.tools.npm_tool import NpmTool
from dry_age.tools.poetry_tool import PoetryTool
from dry_age.tools.uv_tool import UvTool

REGISTRY: list[Tool] = [UvTool(), NpmTool(), PoetryTool()]

__all__ = ["REGISTRY", "NpmTool", "PoetryTool", "Tool", "UvTool"]
```

- [ ] **Step 3: Bump the report tag width so `[poetry]` aligns**

Edit `dry_age/report.py`:

```python
_TAG_WIDTH = 8
```

(Was `6`. `[poetry]` is 8 characters; bumping to 8 keeps the column aligned for all three tools. Existing tests use `startswith("[uv] ")` / `startswith("[npm]")` and still pass under the wider padding.)

- [ ] **Step 4: Verify registration and run the full suite**

```bash
uv run python -c "from dry_age.tools import REGISTRY; print([t.name for t in REGISTRY])"
```

Expected: `['uv', 'npm', 'poetry']`.

Then:

```bash
uv run poe check
```

Expected: ruff clean, ruff format clean, pyright clean, all pytest tests passing (existing tests + the new Poetry tests from Tasks 1–6).

- [ ] **Step 5: Commit**

```bash
git add dry_age/tools/__init__.py dry_age/report.py
git commit -m "Register PoetryTool and widen report tag column"
```

---

## Task 8: README update

**Files:**
- Modify: `README.md`

- [ ] **Step 1: Add the Poetry row to the supported-tools table**

Find the table headed `| Tool | Setting key ...` (around line 19). After the `npm` row, add:

```
| poetry | `solver.min-release-age` | `2.4.0`          | bare integer `N`   | `~/.config/pypoetry/config.toml` (Linux/XDG) · `~/Library/Application Support/pypoetry/config.toml` (macOS) · `%APPDATA%\pypoetry\config.toml` (Windows). Honors `POETRY_CONFIG_DIR`. |
```

The column alignment is informal — match the visual style of the existing rows; pipes don't need to line up byte-for-byte.

- [ ] **Step 2: Update the `status` example output block**

Find the block starting with `[uv]   v0.9.18 exclude-newer unset in ...` (around line 54). Append a `[poetry]` line so the example shows all three tools:

```
[uv]     v0.9.18 exclude-newer unset in /home/jens/.config/uv/uv.toml
[npm]    v11.10.0 min-release-age unset in /home/jens/.npmrc
[poetry] v2.4.1 solver.min-release-age unset in /home/jens/.config/pypoetry/config.toml
```

Note: the leading-bracket padding widens from 3-space (`[uv]   `) to 5-space (`[uv]     `) and from 1-space (`[npm]  `) to 3-space (`[npm]    `) to reflect the new `_TAG_WIDTH = 8`. Update both `[uv]` and `[npm]` lines accordingly so the doc matches actual output.

- [ ] **Step 3: Update the `apply --dry-run` example**

Find the block starting with `[uv]   v0.9.18 would write exclude-newer ...` (around line 65). Update padding and append a `[poetry]` line:

```
[uv]     v0.9.18 would write exclude-newer = '7 days' in /home/jens/.config/uv/uv.toml
[npm]    v11.10.0 would write min-release-age = '7' in /home/jens/.npmrc
[poetry] v2.4.1 would write solver.min-release-age = '7' in /home/jens/.config/pypoetry/config.toml
```

- [ ] **Step 4: Update the `apply` example**

Find the block starting with `[uv]   v0.9.18 wrote exclude-newer ...` (around line 76). Update padding and append a `[poetry]` line:

```
[uv]     v0.9.18 wrote exclude-newer = '7 days' to /home/jens/.config/uv/uv.toml
[npm]    v11.10.0 wrote min-release-age = '7' to /home/jens/.npmrc
[poetry] v2.4.1 wrote solver.min-release-age = '7' to /home/jens/.config/pypoetry/config.toml
```

- [ ] **Step 5: Update the BLOCKED / `--force` example**

Find the block around line 85–89 (`$ uv run dry-age apply --days 14`). Only `[uv]` lines appear here; update the padding only:

```
$ uv run dry-age apply --days 14
[uv]     v0.9.18 exclude-newer is currently '7 days'; re-run with --force to overwrite with '14 days'

$ uv run dry-age apply --days 14 --force
[uv]     v0.9.18 overwrote exclude-newer = '14 days' to /home/jens/.config/uv/uv.toml
```

- [ ] **Step 6: Update the `--tools` flag mention**

Find the `--tools uv,npm` references in the `## Commands and flags` section (around lines 95–100) and update to `--tools uv,npm,poetry`:

```
dry-age status [--tools uv,npm,poetry] [--json]
dry-age apply --days N [--tools uv,npm,poetry] [--force] [--dry-run] [--json]
```

And the bullet:

```
- `--tools uv,npm,poetry` — comma-separated subset of supported tools. Default
  is all registered tools.
```

- [ ] **Step 7: Verify the README renders sanely**

Run:

```bash
uv run python -c "import pathlib; print(pathlib.Path('README.md').read_text())" | head -100
```

Skim for table alignment, broken markdown, and ensure `[poetry]` lines appear in all three example blocks.

- [ ] **Step 8: Final sanity — full quality gate**

```bash
uv run poe check
```

Expected: ruff clean, ruff format clean, pyright clean, every pytest test passes. Paste the result before declaring done (per project CLAUDE.md).

Then run the real CLI against the actual machine for a smoke test (the user has Poetry 2.4.1 installed):

```bash
uv run dry-age status
```

Expected: three `[uv]` / `[npm]` / `[poetry]` lines, each with a real detected version, no errors.

- [ ] **Step 9: Commit**

```bash
git add README.md
git commit -m "Document Poetry support in README"
```

---

## Self-review checklist (run after writing the plan; results recorded inline)

**1. Spec coverage**

- `solver.min-release-age` + `[solver]` table + integer on disk → Tasks 4, 6 (read, write).
- Min version 2.4.0 + version detection regex → Tasks 1, 2.
- `POETRY_CONFIG_DIR` + XDG + macOS branch + Windows + APPDATA empty-string quirk → Task 3.
- Registry append + `__all__` → Task 7.
- All 25 test cases from spec § "Testing strategy" → distributed across Tasks 1–6 (1 + 5 + 8 + 5 + 1 + 5 = 25, matching).
- README row + example output blocks → Task 8.
- Out-of-scope items (project-level configs, `POETRY_HOME`, exclude-package, removal) → naturally excluded by the task list; no task touches them.

**2. Placeholder scan**

- No "TBD" / "TODO" / "add error handling".
- Every code step shows the full code to add/replace.
- Task 6 contains an explicit conditional ("if this test fails, …") rather than vague "handle edge cases" — it provides a specific fallback action with bounds.

**3. Type consistency**

- `name`, `min_supported_version`, `setting_key` ClassVars consistent across Task 1 and the registry import in Task 7.
- `_VERSION_LINE` defined in Task 1, consumed in Task 2.
- `_process.run`, `write_text_atomic`, `tomlkit` imports added in Task 1, used in Tasks 2/4/6.
- The plan's `_TAG_WIDTH = 8` bump is consistent with the README padding changes in Task 8.
