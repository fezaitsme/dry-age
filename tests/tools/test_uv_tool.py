import sys
from pathlib import Path

import pytest
from packaging.version import Version

from dry_age.tools.uv_tool import UvTool


def test_detect_version_parses_uv_output(fake_process):
    fake_process.expect(["uv", "--version"], stdout="uv 0.10.8 (a1b2c3d 2026-03-03)\n")
    assert UvTool().detect_version() == Version("0.10.8")


def test_detect_version_returns_none_when_missing(fake_process):
    fake_process.missing(["uv", "--version"])
    assert UvTool().detect_version() is None


def test_detect_version_returns_none_on_nonzero_exit(fake_process):
    fake_process.expect(["uv", "--version"], stdout="", returncode=1)
    assert UvTool().detect_version() is None


def test_config_path_linux(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(Path, "home", classmethod(lambda _cls: tmp_path))
    assert UvTool().config_path() == tmp_path / ".config" / "uv" / "uv.toml"


def test_config_path_windows(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setenv("APPDATA", str(tmp_path))
    assert UvTool().config_path() == tmp_path / "uv" / "uv.toml"


def test_config_path_windows_without_appdata(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.delenv("APPDATA", raising=False)
    monkeypatch.setattr(Path, "home", classmethod(lambda _cls: tmp_path))
    assert UvTool().config_path() == tmp_path / "AppData" / "Roaming" / "uv" / "uv.toml"


def test_config_path_windows_with_empty_appdata(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setenv("APPDATA", "")
    monkeypatch.setattr(Path, "home", classmethod(lambda _cls: tmp_path))
    assert (
        UvTool().config_path() == tmp_path / "AppData" / "Roaming" / "uv" / "uv.toml"
    )


def test_read_current_value_returns_none_when_file_missing(tmp_path: Path, monkeypatch):
    tool = UvTool()
    monkeypatch.setattr(tool, "config_path", lambda: tmp_path / "missing.toml")
    assert tool.read_current_value() is None


def test_read_current_value_returns_none_when_key_missing(tmp_path: Path, monkeypatch):
    cfg = tmp_path / "uv.toml"
    cfg.write_text('other = "thing"\n', encoding="utf-8")
    tool = UvTool()
    monkeypatch.setattr(tool, "config_path", lambda: cfg)
    assert tool.read_current_value() is None


def test_read_current_value_returns_string(tmp_path: Path, monkeypatch):
    cfg = tmp_path / "uv.toml"
    cfg.write_text('exclude-newer = "7 days"\n', encoding="utf-8")
    tool = UvTool()
    monkeypatch.setattr(tool, "config_path", lambda: cfg)
    assert tool.read_current_value() == "7 days"


def test_format_value():
    assert UvTool().format_value(7) == "7 days"
    assert UvTool().format_value(1) == "1 days"


def test_write_value_creates_file(tmp_path: Path, monkeypatch):
    cfg = tmp_path / "nested" / "uv.toml"
    tool = UvTool()
    monkeypatch.setattr(tool, "config_path", lambda: cfg)
    tool.write_value("7 days")
    assert 'exclude-newer = "7 days"' in cfg.read_text(encoding="utf-8")


def test_write_value_preserves_other_keys_and_comments(tmp_path: Path, monkeypatch):
    cfg = tmp_path / "uv.toml"
    cfg.write_text(
        '# user-managed config\nother = "thing"\nexclude-newer = "14 days"\n',
        encoding="utf-8",
    )
    tool = UvTool()
    monkeypatch.setattr(tool, "config_path", lambda: cfg)
    tool.write_value("7 days")
    text = cfg.read_text(encoding="utf-8")
    assert "# user-managed config" in text
    assert 'other = "thing"' in text
    assert 'exclude-newer = "7 days"' in text
    assert "14 days" not in text


def test_min_supported_version_attribute():
    assert UvTool.min_supported_version == Version("0.9.17")
    assert UvTool.setting_key == "exclude-newer"
    assert UvTool.name == "uv"
