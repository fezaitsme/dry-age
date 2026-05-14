from typing import ClassVar

from packaging.version import Version

from dry_age.tools.base import Tool


class PoetryTool(Tool):
    name: ClassVar[str] = "poetry"
    min_supported_version: ClassVar[Version] = Version("2.4.0")
    setting_key: ClassVar[str] = "solver.min-release-age"

    def detect_version(self):
        raise NotImplementedError

    def config_path(self):
        raise NotImplementedError

    def read_current_value(self):
        raise NotImplementedError

    def format_value(self, days):
        raise NotImplementedError

    def write_value(self, value):
        raise NotImplementedError
