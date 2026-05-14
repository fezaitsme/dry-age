import os
import re
import sys
from pathlib import Path
from typing import ClassVar

import tomlkit
from packaging.version import InvalidVersion, Version

import dry_age.process as _process
from dry_age.atomic_write import write_text_atomic
from dry_age.tools.base import Tool

_VERSION_LINE = re.compile(r"^uv\s+(\S+)")


class UvTool(Tool):
    name: ClassVar[str] = "uv"
    # Placeholder pinned to the first uv release accepting duration strings
    # in exclude-newer. Verify against astral-sh/uv changelog and adjust
    # if needed; the protocol guarantees a string comparison so the exact
    # floor only affects the upgrade-required threshold.
    min_supported_version: ClassVar[Version] = Version("0.7.0")
    setting_key: ClassVar[str] = "exclude-newer"

    def detect_version(self) -> Version | None:
        proc = _process.run(["uv", "--version"])
        if proc is None or proc.returncode != 0:
            return None
        match = _VERSION_LINE.match(proc.stdout.strip())
        if not match:
            return None
        try:
            return Version(match.group(1))
        except InvalidVersion:
            return None

    def config_path(self) -> Path:
        if sys.platform == "win32":
            base = Path(os.environ["APPDATA"])
        else:
            base = Path.home() / ".config"
        return base / "uv" / "uv.toml"

    def read_current_value(self) -> str | None:
        path = self.config_path()
        if not path.exists():
            return None
        doc = tomlkit.parse(path.read_text(encoding="utf-8"))
        value = doc.get(self.setting_key)
        return None if value is None else str(value)

    def format_value(self, days: int) -> str:
        return f"{days} days"

    def write_value(self, value: str) -> None:
        path = self.config_path()
        if path.exists():
            doc = tomlkit.parse(path.read_text(encoding="utf-8"))
        else:
            doc = tomlkit.document()
        doc[self.setting_key] = value
        write_text_atomic(path, tomlkit.dumps(doc))
