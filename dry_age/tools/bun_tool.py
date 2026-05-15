import os
from pathlib import Path
from typing import ClassVar

import tomlkit
from packaging.version import InvalidVersion, Version

import dry_age.process as _process
from dry_age.atomic_write import write_text_atomic
from dry_age.tools.base import Tool


class BunTool(Tool):
    name: ClassVar[str] = "bun"
    min_supported_version: ClassVar[Version] = Version("1.3.0")
    setting_key: ClassVar[str] = "install.minimumReleaseAge"

    _SECONDS_PER_DAY: ClassVar[int] = 86_400

    def detect_version(self) -> Version | None:
        proc = _process.run(["bun", "--version"])
        if proc is None or proc.returncode != 0:
            return None
        try:
            return Version(proc.stdout.strip())
        except InvalidVersion:
            return None

    def config_path(self) -> Path:
        xdg = os.environ.get("XDG_CONFIG_HOME")
        if xdg:
            return Path(xdg) / ".bunfig.toml"
        return Path.home() / ".bunfig.toml"

    def read_current_value(self) -> str | None:
        path = self.config_path()
        if not path.exists():
            return None
        doc = tomlkit.parse(path.read_text(encoding="utf-8"))
        install = doc.get("install")
        if install is None or not hasattr(install, "get"):
            return None
        value = install.get("minimumReleaseAge")
        return None if value is None else str(value)

    def format_value(self, days: int) -> str:
        return str(days * self._SECONDS_PER_DAY)

    def write_value(self, value: str) -> None:
        path = self.config_path()
        if path.exists():
            doc = tomlkit.parse(path.read_text(encoding="utf-8"))
        else:
            doc = tomlkit.document()
        install = doc.get("install")
        if install is None or not hasattr(install, "__setitem__"):
            install = tomlkit.table()
            doc["install"] = install
        install["minimumReleaseAge"] = int(value)
        write_text_atomic(path, tomlkit.dumps(doc))
