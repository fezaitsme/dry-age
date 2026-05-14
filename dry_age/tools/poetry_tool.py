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
        override = os.environ.get("POETRY_CONFIG_DIR")
        if override:
            return Path(override) / "config.toml"
        if sys.platform == "win32":
            appdata = os.environ.get("APPDATA")
            base = Path(appdata) if appdata else Path.home() / "AppData" / "Roaming"
            return base / "pypoetry" / "config.toml"
        if sys.platform == "darwin":
            return (
                Path.home()
                / "Library"
                / "Application Support"
                / "pypoetry"
                / "config.toml"
            )
        xdg = os.environ.get("XDG_CONFIG_HOME")
        base = Path(xdg) if xdg else Path.home() / ".config"
        return base / "pypoetry" / "config.toml"

    def read_current_value(self) -> str | None:
        path = self.config_path()
        if not path.exists():
            return None
        doc = tomlkit.parse(path.read_text(encoding="utf-8"))
        solver = doc.get("solver")
        if solver is None or not hasattr(solver, "get"):
            return None
        value = solver.get("min-release-age")
        return None if value is None else str(value)

    def format_value(self, days: int) -> str:
        return str(days)

    def write_value(self, value: str) -> None:
        path = self.config_path()
        if path.exists():
            doc = tomlkit.parse(path.read_text(encoding="utf-8"))
        else:
            doc = tomlkit.document()
        solver = doc.get("solver")
        if solver is None or not hasattr(solver, "__setitem__"):
            solver = tomlkit.table()
            doc["solver"] = solver
        solver["min-release-age"] = int(value)
        write_text_atomic(path, tomlkit.dumps(doc))
