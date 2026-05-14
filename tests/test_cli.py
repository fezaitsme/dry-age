import json
from pathlib import Path
from typing import ClassVar

import pytest
from packaging.version import Version

from dry_age.cli import main
from dry_age.tools.base import Tool


class _FakeTool(Tool):
    name: ClassVar[str] = "fake"
    min_supported_version: ClassVar[Version] = Version("1.0.0")
    setting_key: ClassVar[str] = "min-age"

    def __init__(
        self,
        *,
        version: Version | None = Version("1.5.0"),
        current: str | None = None,
    ) -> None:
        self._version = version
        self._current = current
        self.writes: list[str] = []

    def detect_version(self):
        return self._version

    def config_path(self):
        return Path("/tmp/cfg")

    def read_current_value(self):
        return self._current

    def format_value(self, days):
        return f"{days}d"

    def write_value(self, value):
        self.writes.append(value)
        self._current = value


def _named(name: str, **kwargs) -> _FakeTool:
    """Build a _FakeTool subclass whose `name` ClassVar is set properly."""
    cls = type(f"_FakeTool_{name}", (_FakeTool,), {"name": name})
    return cls(**kwargs)


@pytest.fixture
def fake_registry(monkeypatch: pytest.MonkeyPatch):
    import dry_age.cli as cli_mod

    tools = [_named("alpha"), _named("beta")]
    monkeypatch.setattr(cli_mod, "REGISTRY", tools)
    return tools


def test_no_args_prints_help(capsys: pytest.CaptureFixture[str]):
    code = main([])
    out = capsys.readouterr().out
    assert code == 0
    assert "usage:" in out.lower()


def test_status_runs_for_all_tools(fake_registry, capsys: pytest.CaptureFixture[str]):
    code = main(["status"])
    out = capsys.readouterr().out
    assert code == 0
    assert "[alpha]" in out
    assert "[beta]" in out


def test_status_tools_filter(fake_registry, capsys: pytest.CaptureFixture[str]):
    code = main(["status", "--tools", "alpha"])
    out = capsys.readouterr().out
    assert code == 0
    assert "[alpha]" in out
    assert "[beta]" not in out


def test_status_unknown_tool_errors(fake_registry, capsys: pytest.CaptureFixture[str]):
    with pytest.raises(SystemExit) as exc_info:
        main(["status", "--tools", "bogus"])
    assert exc_info.value.code == 2


def test_status_json(fake_registry, capsys: pytest.CaptureFixture[str]):
    code = main(["status", "--json"])
    out = capsys.readouterr().out
    assert code == 0
    data = json.loads(out)
    assert [t["tool"] for t in data["tools"]] == ["alpha", "beta"]


def test_apply_requires_days(fake_registry):
    with pytest.raises(SystemExit) as exc_info:
        main(["apply"])
    assert exc_info.value.code == 2


def test_apply_rejects_zero_days(fake_registry):
    with pytest.raises(SystemExit) as exc_info:
        main(["apply", "--days", "0"])
    assert exc_info.value.code == 2


def test_apply_rejects_negative_days(fake_registry):
    with pytest.raises(SystemExit) as exc_info:
        main(["apply", "--days", "-3"])
    assert exc_info.value.code == 2


def test_apply_writes_value(fake_registry, capsys: pytest.CaptureFixture[str]):
    code = main(["apply", "--days", "7"])
    out = capsys.readouterr().out
    assert code == 0
    assert fake_registry[0].writes == ["7d"]
    assert fake_registry[1].writes == ["7d"]
    assert "[alpha]" in out


def test_apply_dry_run_does_not_write(fake_registry):
    code = main(["apply", "--days", "7", "--dry-run"])
    assert code == 0
    assert fake_registry[0].writes == []
    assert fake_registry[1].writes == []


def test_apply_tools_filter(fake_registry):
    code = main(["apply", "--days", "7", "--tools", "alpha"])
    assert code == 0
    assert fake_registry[0].writes == ["7d"]
    assert fake_registry[1].writes == []


def test_apply_json_output(fake_registry, capsys: pytest.CaptureFixture[str]):
    code = main(["apply", "--days", "7", "--json"])
    out = capsys.readouterr().out
    assert code == 0
    data = json.loads(out)
    assert [t["status"] for t in data["tools"]] == ["ok", "ok"]


def test_exit_1_when_any_tool_errors(monkeypatch: pytest.MonkeyPatch, capsys):
    import dry_age.cli as cli_mod

    class _Boom(_FakeTool):
        name: ClassVar[str] = "boom"

        def write_value(self, value):
            raise PermissionError("denied")

    monkeypatch.setattr(cli_mod, "REGISTRY", [_Boom()])
    code = main(["apply", "--days", "7"])
    assert code == 1


def test_exit_0_when_not_installed(monkeypatch: pytest.MonkeyPatch, capsys):
    import dry_age.cli as cli_mod

    monkeypatch.setattr(cli_mod, "REGISTRY", [_named("missing", version=None)])
    code = main(["apply", "--days", "7"])
    assert code == 0
