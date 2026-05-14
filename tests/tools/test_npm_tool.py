from pathlib import Path

from packaging.version import Version

from dry_age.tools.npm_tool import NpmTool


def test_detect_version_parses_npm_output(fake_process):
    fake_process.expect(["npm", "--version"], stdout="11.10.0\n")
    assert NpmTool().detect_version() == Version("11.10.0")


def test_detect_version_returns_none_when_missing(fake_process):
    fake_process.missing(["npm", "--version"])
    assert NpmTool().detect_version() is None


def test_detect_version_returns_none_on_nonzero_exit(fake_process):
    fake_process.expect(["npm", "--version"], stdout="", returncode=1)
    assert NpmTool().detect_version() is None


def test_config_path_from_npm(fake_process, tmp_path: Path):
    target = tmp_path / ".npmrc"
    fake_process.expect(["npm", "config", "get", "userconfig"], stdout=f"{target}\n")
    assert NpmTool().config_path() == target


def test_config_path_cached(fake_process, tmp_path: Path):
    target = tmp_path / ".npmrc"
    fake_process.expect(["npm", "config", "get", "userconfig"], stdout=f"{target}\n")
    tool = NpmTool()
    first = tool.config_path()
    second = tool.config_path()
    assert first == second == target


def test_config_path_falls_back_when_npm_returns_empty(
    fake_process, tmp_path: Path, monkeypatch
):
    fake_process.expect(["npm", "config", "get", "userconfig"], stdout="\n")
    monkeypatch.setattr(Path, "home", classmethod(lambda _cls: tmp_path))
    assert NpmTool().config_path() == tmp_path / ".npmrc"


def test_config_path_falls_back_when_npm_returns_undefined(
    fake_process, tmp_path: Path, monkeypatch
):
    fake_process.expect(["npm", "config", "get", "userconfig"], stdout="undefined\n")
    monkeypatch.setattr(Path, "home", classmethod(lambda _cls: tmp_path))
    assert NpmTool().config_path() == tmp_path / ".npmrc"


def test_config_path_falls_back_when_npm_missing(
    fake_process, tmp_path: Path, monkeypatch
):
    fake_process.missing(["npm", "config", "get", "userconfig"])
    monkeypatch.setattr(Path, "home", classmethod(lambda _cls: tmp_path))
    assert NpmTool().config_path() == tmp_path / ".npmrc"


def test_read_current_value_returns_none_when_file_missing(tmp_path: Path, monkeypatch):
    tool = NpmTool()
    monkeypatch.setattr(tool, "config_path", lambda: tmp_path / "missing")
    assert tool.read_current_value() is None


def test_read_current_value_returns_none_when_key_missing(tmp_path: Path, monkeypatch):
    cfg = tmp_path / ".npmrc"
    cfg.write_text("registry=https://registry.npmjs.org/\n", encoding="utf-8")
    tool = NpmTool()
    monkeypatch.setattr(tool, "config_path", lambda: cfg)
    assert tool.read_current_value() is None


def test_read_current_value_no_spaces(tmp_path: Path, monkeypatch):
    cfg = tmp_path / ".npmrc"
    cfg.write_text("min-release-age=7\n", encoding="utf-8")
    tool = NpmTool()
    monkeypatch.setattr(tool, "config_path", lambda: cfg)
    assert tool.read_current_value() == "7"


def test_read_current_value_with_spaces(tmp_path: Path, monkeypatch):
    cfg = tmp_path / ".npmrc"
    cfg.write_text("min-release-age = 14\n", encoding="utf-8")
    tool = NpmTool()
    monkeypatch.setattr(tool, "config_path", lambda: cfg)
    assert tool.read_current_value() == "14"


def test_read_current_value_ignores_commented_lines(tmp_path: Path, monkeypatch):
    cfg = tmp_path / ".npmrc"
    cfg.write_text("# min-release-age=99\n; min-release-age=42\n", encoding="utf-8")
    tool = NpmTool()
    monkeypatch.setattr(tool, "config_path", lambda: cfg)
    assert tool.read_current_value() is None


def test_format_value():
    assert NpmTool().format_value(7) == "7"
    assert NpmTool().format_value(1) == "1"


def test_write_value_creates_file(tmp_path: Path, monkeypatch):
    cfg = tmp_path / "nested" / ".npmrc"
    tool = NpmTool()
    monkeypatch.setattr(tool, "config_path", lambda: cfg)
    tool.write_value("7")
    assert cfg.read_text(encoding="utf-8").endswith("min-release-age=7\n")


def test_write_value_updates_existing_line_preserves_comment(
    tmp_path: Path, monkeypatch
):
    cfg = tmp_path / ".npmrc"
    cfg.write_text(
        "registry=https://registry.npmjs.org/\n"
        "min-release-age = 14 ; cooldown\n"
        "audit-level=high\n",
        encoding="utf-8",
    )
    tool = NpmTool()
    monkeypatch.setattr(tool, "config_path", lambda: cfg)
    tool.write_value("7")
    text = cfg.read_text(encoding="utf-8")
    assert "registry=https://registry.npmjs.org/" in text
    assert "audit-level=high" in text
    assert "min-release-age = 7 ; cooldown" in text
    assert "14" not in text


def test_write_value_appends_if_missing(tmp_path: Path, monkeypatch):
    cfg = tmp_path / ".npmrc"
    cfg.write_text("registry=https://registry.npmjs.org/\n", encoding="utf-8")
    tool = NpmTool()
    monkeypatch.setattr(tool, "config_path", lambda: cfg)
    tool.write_value("7")
    text = cfg.read_text(encoding="utf-8")
    assert text == "registry=https://registry.npmjs.org/\nmin-release-age=7\n"


def test_write_value_preserves_crlf(tmp_path: Path, monkeypatch):
    cfg = tmp_path / ".npmrc"
    cfg.write_bytes(b"registry=https://registry.npmjs.org/\r\nmin-release-age=14\r\n")
    tool = NpmTool()
    monkeypatch.setattr(tool, "config_path", lambda: cfg)
    tool.write_value("7")
    assert (
        cfg.read_bytes()
        == b"registry=https://registry.npmjs.org/\r\nmin-release-age=7\r\n"
    )


def test_class_attributes():
    assert NpmTool.name == "npm"
    assert NpmTool.setting_key == "min-release-age"
    assert NpmTool.min_supported_version == Version("11.10.0")
