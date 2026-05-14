import sys
from pathlib import Path

import pytest
from packaging.version import Version

from dry_age.tools.poetry_tool import PoetryTool


def test_class_constants():
    assert PoetryTool.name == "poetry"
    assert PoetryTool.min_supported_version == Version("2.4.0")
    assert PoetryTool.setting_key == "solver.min-release-age"


def test_detect_version_parses_poetry_output(fake_process):
    fake_process.expect(["poetry", "--version"], stdout="Poetry (version 2.4.1)\n")
    assert PoetryTool().detect_version() == Version("2.4.1")


def test_detect_version_handles_local_version_suffix(fake_process):
    fake_process.expect(["poetry", "--version"], stdout="Poetry (version 2.4.1+abc)\n")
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


def test_config_path_linux_default(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.delenv("POETRY_CONFIG_DIR", raising=False)
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    monkeypatch.setattr(Path, "home", classmethod(lambda _cls: tmp_path))
    assert (
        PoetryTool().config_path() == tmp_path / ".config" / "pypoetry" / "config.toml"
    )


def test_config_path_linux_honors_xdg_config_home(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.delenv("POETRY_CONFIG_DIR", raising=False)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    assert PoetryTool().config_path() == tmp_path / "xdg" / "pypoetry" / "config.toml"


def test_config_path_linux_ignores_empty_xdg_config_home(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.delenv("POETRY_CONFIG_DIR", raising=False)
    monkeypatch.setenv("XDG_CONFIG_HOME", "")
    monkeypatch.setattr(Path, "home", classmethod(lambda _cls: tmp_path))
    assert (
        PoetryTool().config_path() == tmp_path / ".config" / "pypoetry" / "config.toml"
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
    assert PoetryTool().config_path() == tmp_path / "pypoetry" / "config.toml"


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
    assert PoetryTool().config_path() == tmp_path / "override" / "config.toml"


def test_config_path_linux_ignores_empty_poetry_config_dir(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setenv("POETRY_CONFIG_DIR", "")
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    monkeypatch.setattr(Path, "home", classmethod(lambda _cls: tmp_path))
    assert (
        PoetryTool().config_path() == tmp_path / ".config" / "pypoetry" / "config.toml"
    )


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


def test_format_value():
    tool = PoetryTool()
    assert tool.format_value(7) == "7"
    assert tool.format_value(1) == "1"


def test_write_value_creates_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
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
    assert "solver.min-release-age = 7" in text
    assert "14" not in text
    assert text.count("min-release-age") == 1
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
