from dataclasses import dataclass
from enum import StrEnum


class Status(StrEnum):
    OK = "ok"
    NO_OP = "no_op"
    BLOCKED = "blocked"
    UPGRADE_REQUIRED = "upgrade_required"
    NOT_INSTALLED = "not_installed"
    ERROR = "error"


@dataclass(frozen=True, slots=True)
class Result:
    tool: str
    status: Status
    detected_version: str | None
    min_version: str
    config_path: str | None
    current_value: str | None
    target_value: str | None
    message: str
