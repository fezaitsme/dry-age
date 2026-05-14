from pathlib import Path
from typing import ClassVar

from packaging.version import Version

from dry_age.result import Status
from dry_age.status import gather_status
from dry_age.tools.base import Tool


class FakeTool(Tool):
    name: ClassVar[str] = "fake"
    min_supported_version: ClassVar[Version] = Version("1.0.0")
    setting_key: ClassVar[str] = "min-age"

    def __init__(
        self,
        *,
        version: Version | None = Version("1.5.0"),
        current: str | None = None,
        read_raises: Exception | None = None,
    ) -> None:
        self._version = version
        self._current = current
        self._read_raises = read_raises

    def detect_version(self) -> Version | None:
        return self._version

    def config_path(self) -> Path:
        return Path("/tmp/fake.cfg")

    def read_current_value(self) -> str | None:
        if self._read_raises:
            raise self._read_raises
        return self._current

    def format_value(self, days: int) -> str:
        return f"{days}d"

    def write_value(self, value: str) -> None:
        raise AssertionError("write_value must not be called by status")


def test_status_not_installed():
    result = gather_status(FakeTool(version=None))
    assert result.status == Status.NOT_INSTALLED


def test_status_upgrade_required():
    result = gather_status(FakeTool(version=Version("0.9.0")))
    assert result.status == Status.UPGRADE_REQUIRED


def test_status_reports_unset_value():
    result = gather_status(FakeTool(current=None))
    assert result.status == Status.OK
    assert result.current_value is None
    assert "unset" in result.message.lower()


def test_status_reports_set_value():
    result = gather_status(FakeTool(current="7d"))
    assert result.status == Status.OK
    assert result.current_value == "7d"
    assert "7d" in result.message


def test_status_error_on_read_failure():
    result = gather_status(FakeTool(read_raises=OSError("nope")))
    assert result.status == Status.ERROR
    assert "nope" in result.message
