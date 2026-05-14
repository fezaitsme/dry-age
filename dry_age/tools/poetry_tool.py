import re
from pathlib import Path
from typing import ClassVar

from packaging.version import InvalidVersion, Version

import dry_age.process as _process
from dry_age.tools.base import Tool

_VERSION_LINE = re.compile(r"Poetry \(version\s+(\S+?)\)")


class PoetryTool(Tool):
    name: ClassVar[str] = "poetry"
    min_supported_version: ClassVar[Version] = Version("2.4.0")
    setting_key: ClassVar[str] = "solver.min-release-age"

    def detect_version(self) -> Version | None:
        proc = _process.run(["poetry", "--version"])
        if proc is None or proc.returncode != 0:
            return None
        match = _VERSION_LINE.search(proc.stdout)
        if not match:
            return None
        try:
            return Version(match.group(1))
        except InvalidVersion:
            return None

    def config_path(self) -> Path:
        raise NotImplementedError

    def read_current_value(self) -> str | None:
        raise NotImplementedError

    def format_value(self, days: int) -> str:
        raise NotImplementedError

    def write_value(self, value: str) -> None:
        raise NotImplementedError
