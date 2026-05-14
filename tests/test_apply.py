from pathlib import Path
from typing import ClassVar

from packaging.version import Version

from dry_age.apply import apply_tool
from dry_age.result import Status
from dry_age.tools.base import Tool


class FakeTool(Tool):
    """In-memory Tool used to exercise every apply_tool branch."""

    name: ClassVar[str] = "fake"
    min_supported_version: ClassVar[Version] = Version("1.0.0")
    setting_key: ClassVar[str] = "min-age"

    def __init__(
        self,
        *,
        version: Version | None = Version("1.5.0"),
        current: str | None = None,
        write_raises: Exception | None = None,
    ) -> None:
        self._version = version
        self._current = current
        self._write_raises = write_raises
        self.write_calls: list[str] = []

    def detect_version(self) -> Version | None:
        return self._version

    def config_path(self) -> Path:
        return Path("/tmp/fake.cfg")

    def read_current_value(self) -> str | None:
        return self._current

    def format_value(self, days: int) -> str:
        return f"{days}d"

    def write_value(self, value: str) -> None:
        if self._write_raises is not None:
            raise self._write_raises
        self.write_calls.append(value)
        self._current = value


def test_not_installed():
    tool = FakeTool(version=None)
    result = apply_tool(tool, days=7, force=False, dry_run=False)
    assert result.status == Status.NOT_INSTALLED
    assert result.detected_version is None
    assert tool.write_calls == []


def test_upgrade_required():
    tool = FakeTool(version=Version("0.9.0"))
    result = apply_tool(tool, days=7, force=False, dry_run=False)
    assert result.status == Status.UPGRADE_REQUIRED
    assert "1.0.0" in result.message
    assert tool.write_calls == []


def test_writes_when_value_missing():
    tool = FakeTool(current=None)
    result = apply_tool(tool, days=7, force=False, dry_run=False)
    assert result.status == Status.OK
    assert tool.write_calls == ["7d"]
    assert result.current_value is None
    assert result.target_value == "7d"


def test_no_op_when_value_matches():
    tool = FakeTool(current="7d")
    result = apply_tool(tool, days=7, force=False, dry_run=False)
    assert result.status == Status.NO_OP
    assert tool.write_calls == []
    assert result.current_value == "7d"


def test_blocked_when_value_differs_without_force():
    tool = FakeTool(current="14d")
    result = apply_tool(tool, days=7, force=False, dry_run=False)
    assert result.status == Status.BLOCKED
    assert "force" in result.message.lower()
    assert tool.write_calls == []


def test_force_overwrites_differing_value():
    tool = FakeTool(current="14d")
    result = apply_tool(tool, days=7, force=True, dry_run=False)
    assert result.status == Status.OK
    assert tool.write_calls == ["7d"]


def test_dry_run_does_not_write_when_missing():
    tool = FakeTool(current=None)
    result = apply_tool(tool, days=7, force=False, dry_run=True)
    assert result.status == Status.OK
    assert "would" in result.message.lower()
    assert tool.write_calls == []


def test_dry_run_blocked_without_force():
    tool = FakeTool(current="14d")
    result = apply_tool(tool, days=7, force=False, dry_run=True)
    assert result.status == Status.BLOCKED
    assert tool.write_calls == []


def test_dry_run_with_force_does_not_write():
    tool = FakeTool(current="14d")
    result = apply_tool(tool, days=7, force=True, dry_run=True)
    assert result.status == Status.OK
    assert "would" in result.message.lower()
    assert tool.write_calls == []


def test_error_on_write_failure():
    tool = FakeTool(current=None, write_raises=PermissionError("denied"))
    result = apply_tool(tool, days=7, force=False, dry_run=False)
    assert result.status == Status.ERROR
    assert "denied" in result.message
    assert tool.write_calls == []
