from pathlib import Path
from typing import ClassVar

from packaging.version import Version

from dry_age.tools.base import Tool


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
