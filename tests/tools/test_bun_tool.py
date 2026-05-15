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
