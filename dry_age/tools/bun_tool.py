from pathlib import Path
from typing import ClassVar

from packaging.version import Version

from dry_age.tools.base import Tool


class BunTool(Tool):
    name: ClassVar[str] = "bun"
    min_supported_version: ClassVar[Version] = Version("1.3.0")
    setting_key: ClassVar[str] = "install.minimumReleaseAge"

    _SECONDS_PER_DAY: ClassVar[int] = 86_400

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
