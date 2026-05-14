from abc import ABC, abstractmethod
from pathlib import Path
from typing import ClassVar

from packaging.version import Version


class Tool(ABC):
    """Contract every supported package manager implements.

    Invariants:
      - Absence (missing binary, missing file, missing key) returns None.
        Exceptions are reserved for things that should work and didn't
        (corrupt config, permission denied, etc.).
      - The shared apply/status drivers in dry_age.apply / dry_age.status
        are the only callers; they convert any exception raised by these
        methods into a Result(status=ERROR, ...).
    """

    name: ClassVar[str]
    min_supported_version: ClassVar[Version]
    setting_key: ClassVar[str]

    @abstractmethod
    def detect_version(self) -> Version | None:
        """Detected version of the tool, or None when the binary is missing."""

    @abstractmethod
    def config_path(self) -> Path:
        """User-level config file path. May not exist yet."""

    @abstractmethod
    def read_current_value(self) -> str | None:
        """Raw on-disk string value of the setting, or None if unset/missing."""

    @abstractmethod
    def format_value(self, days: int) -> str:
        """Convert a days integer to the tool's on-disk representation."""

    @abstractmethod
    def write_value(self, value: str) -> None:
        """Persist the value to config_path(), preserving surrounding content."""
