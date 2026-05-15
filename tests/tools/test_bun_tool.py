import sys
from pathlib import Path

import pytest
from packaging.version import Version

from dry_age.tools.bun_tool import BunTool


def test_class_constants():
    assert BunTool.name == "bun"
    assert BunTool.min_supported_version == Version("1.3.0")
    assert BunTool.setting_key == "install.minimumReleaseAge"


def test_detect_version_parses_bun_output(fake_process):
    fake_process.expect(["bun", "--version"], stdout="1.3.0\n")
    assert BunTool().detect_version() == Version("1.3.0")


def test_detect_version_returns_none_when_missing(fake_process):
    fake_process.missing(["bun", "--version"])
    assert BunTool().detect_version() is None


def test_detect_version_returns_none_on_nonzero_exit(fake_process):
    fake_process.expect(["bun", "--version"], stdout="", returncode=1)
    assert BunTool().detect_version() is None


def test_detect_version_returns_none_on_unparsable_output(fake_process):
    fake_process.expect(["bun", "--version"], stdout="bun-1.3.0\n")
    assert BunTool().detect_version() is None


def test_config_path_default(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    monkeypatch.setattr(Path, "home", classmethod(lambda _cls: tmp_path))
    assert BunTool().config_path() == tmp_path / ".bunfig.toml"


def test_config_path_honors_xdg_config_home(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    assert BunTool().config_path() == tmp_path / "xdg" / ".bunfig.toml"


def test_config_path_ignores_empty_xdg_config_home(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setenv("XDG_CONFIG_HOME", "")
    monkeypatch.setattr(Path, "home", classmethod(lambda _cls: tmp_path))
    assert BunTool().config_path() == tmp_path / ".bunfig.toml"


def test_config_path_windows_default(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    monkeypatch.setattr(Path, "home", classmethod(lambda _cls: tmp_path))
    assert BunTool().config_path() == tmp_path / ".bunfig.toml"


def test_read_current_value_returns_none_when_file_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    tool = BunTool()
    monkeypatch.setattr(tool, "config_path", lambda: tmp_path / "missing.toml")
    assert tool.read_current_value() is None


def test_read_current_value_returns_none_when_install_table_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    cfg = tmp_path / ".bunfig.toml"
    cfg.write_text('[run]\nbun = "1.3.0"\n', encoding="utf-8")
    tool = BunTool()
    monkeypatch.setattr(tool, "config_path", lambda: cfg)
    assert tool.read_current_value() is None


def test_read_current_value_returns_none_when_key_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    cfg = tmp_path / ".bunfig.toml"
    cfg.write_text("[install]\nother = true\n", encoding="utf-8")
    tool = BunTool()
    monkeypatch.setattr(tool, "config_path", lambda: cfg)
    assert tool.read_current_value() is None


def test_read_current_value_returns_string_from_table_form(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    cfg = tmp_path / ".bunfig.toml"
    cfg.write_text("[install]\nminimumReleaseAge = 604800\n", encoding="utf-8")
    tool = BunTool()
    monkeypatch.setattr(tool, "config_path", lambda: cfg)
    assert tool.read_current_value() == "604800"


def test_read_current_value_returns_string_from_dotted_form(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    cfg = tmp_path / ".bunfig.toml"
    cfg.write_text("install.minimumReleaseAge = 604800\n", encoding="utf-8")
    tool = BunTool()
    monkeypatch.setattr(tool, "config_path", lambda: cfg)
    assert tool.read_current_value() == "604800"


def test_format_value_converts_days_to_seconds():
    tool = BunTool()
    assert tool.format_value(1) == "86400"
    assert tool.format_value(7) == "604800"
    assert tool.format_value(30) == "2592000"


def test_write_value_creates_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    cfg = tmp_path / "nested" / ".bunfig.toml"
    tool = BunTool()
    monkeypatch.setattr(tool, "config_path", lambda: cfg)
    tool.write_value("604800")
    text = cfg.read_text(encoding="utf-8")
    assert "[install]" in text
    assert "minimumReleaseAge = 604800" in text


def test_write_value_preserves_other_tables_and_comments(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    cfg = tmp_path / ".bunfig.toml"
    cfg.write_text(
        '# user-managed config\n[run]\nbun = "1.3.0"\n',
        encoding="utf-8",
    )
    tool = BunTool()
    monkeypatch.setattr(tool, "config_path", lambda: cfg)
    tool.write_value("604800")
    text = cfg.read_text(encoding="utf-8")
    assert "# user-managed config" in text
    assert "[run]" in text
    assert 'bun = "1.3.0"' in text
    assert "[install]" in text
    assert "minimumReleaseAge = 604800" in text


def test_write_value_updates_existing_table_form_in_place(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    cfg = tmp_path / ".bunfig.toml"
    cfg.write_text("[install]\nminimumReleaseAge = 1209600\n", encoding="utf-8")
    tool = BunTool()
    monkeypatch.setattr(tool, "config_path", lambda: cfg)
    tool.write_value("604800")
    text = cfg.read_text(encoding="utf-8")
    assert "minimumReleaseAge = 604800" in text
    assert "1209600" not in text
    # No duplicate keys
    assert text.count("minimumReleaseAge") == 1


def test_write_value_preserves_top_level_dotted_form(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    cfg = tmp_path / ".bunfig.toml"
    cfg.write_text("install.minimumReleaseAge = 1209600\n", encoding="utf-8")
    tool = BunTool()
    monkeypatch.setattr(tool, "config_path", lambda: cfg)
    tool.write_value("604800")
    text = cfg.read_text(encoding="utf-8")
    # Dotted layout survives the round-trip
    assert "install.minimumReleaseAge = 604800" in text
    assert "1209600" not in text
    assert text.count("minimumReleaseAge") == 1
    # No [install] table was synthesized
    assert "[install]" not in text


def test_write_value_writes_integer_not_string(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    cfg = tmp_path / ".bunfig.toml"
    tool = BunTool()
    monkeypatch.setattr(tool, "config_path", lambda: cfg)
    tool.write_value("604800")
    text = cfg.read_text(encoding="utf-8")
    assert "minimumReleaseAge = 604800" in text
    assert 'minimumReleaseAge = "604800"' not in text
