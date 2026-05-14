import re
from pathlib import Path
from typing import ClassVar

from packaging.version import InvalidVersion, Version

import dry_age.process as _process
from dry_age.atomic_write import write_text_atomic
from dry_age.tools.base import Tool

# Matches an uncommented `key=...` line, capturing leading whitespace,
# the separator (with surrounding whitespace), the value, and any trailing
# comment (npm accepts ; and #).
_LINE_RE = re.compile(
    r"^(?P<indent>[ \t]*)"
    r"(?P<key>[A-Za-z0-9_.-]+)"
    r"(?P<sep>[ \t]*=[ \t]*)"
    r"(?P<value>[^;#\r\n]*?)"
    r"(?P<trailing>[ \t]*(?:[;#].*)?)?$"
)


def _split_lines_keep_endings(text: str) -> list[str]:
    """Split keeping line endings so a round-trip is exact."""
    return text.splitlines(keepends=True)


def _detect_line_ending(text: str) -> str:
    """Return the line ending used in `text` (defaults to LF)."""
    if "\r\n" in text:
        return "\r\n"
    if "\n" in text:
        return "\n"
    return "\n"


class NpmTool(Tool):
    name: ClassVar[str] = "npm"
    min_supported_version: ClassVar[Version] = Version("11.10.0")
    setting_key: ClassVar[str] = "min-release-age"

    def __init__(self) -> None:
        self._cached_path: Path | None = None

    def detect_version(self) -> Version | None:
        proc = _process.run(["npm", "--version"])
        if proc is None or proc.returncode != 0:
            return None
        try:
            return Version(proc.stdout.strip())
        except InvalidVersion:
            return None

    def config_path(self) -> Path:
        if self._cached_path is not None:
            return self._cached_path
        proc = _process.run(["npm", "config", "get", "userconfig"])
        # Treat missing/failing/empty/"undefined" stdout as a fall-through to
        # ~/.npmrc rather than letting Path("") collapse to the cwd.
        if proc is None or proc.returncode != 0:
            path = Path.home() / ".npmrc"
        else:
            raw = proc.stdout.strip()
            path = Path(raw) if raw and raw != "undefined" else Path.home() / ".npmrc"
        self._cached_path = path
        return path

    def read_current_value(self) -> str | None:
        path = self.config_path()
        if not path.exists():
            return None
        text = path.read_text(encoding="utf-8")
        for raw in _split_lines_keep_endings(text):
            stripped = raw.lstrip()
            if not stripped or stripped[0] in ";#":
                continue
            match = _LINE_RE.match(raw.rstrip("\r\n"))
            if match and match.group("key") == self.setting_key:
                return match.group("value").rstrip()
        return None

    def format_value(self, days: int) -> str:
        return str(days)

    def write_value(self, value: str) -> None:
        path = self.config_path()
        if path.exists():
            with path.open("r", encoding="utf-8", newline="") as f:
                text = f.read()
        else:
            text = ""
        eol = _detect_line_ending(text)
        lines = _split_lines_keep_endings(text)
        replaced = False
        for i, raw in enumerate(lines):
            stripped = raw.lstrip()
            if not stripped or stripped[0] in ";#":
                continue
            body = raw.rstrip("\r\n")
            ending = raw[len(body) :]
            match = _LINE_RE.match(body)
            if match and match.group("key") == self.setting_key:
                new_body = (
                    match.group("indent")
                    + match.group("key")
                    + match.group("sep")
                    + value
                    + (match.group("trailing") or "")
                )
                lines[i] = new_body + ending
                replaced = True
                break
        if not replaced:
            if lines and not lines[-1].endswith(("\n", "\r")):
                lines[-1] = lines[-1] + eol
            lines.append(f"{self.setting_key}={value}{eol}")
        write_text_atomic(path, "".join(lines))
