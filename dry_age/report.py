import dataclasses
import json
from collections.abc import Iterable

from dry_age.result import Result, Status

_TAG_WIDTH = 6


def render_text(results: Iterable[Result]) -> str:
    lines: list[str] = []
    for r in results:
        tag = f"[{r.tool}]".ljust(_TAG_WIDTH)
        version = f"v{r.detected_version} " if r.detected_version else ""
        if r.status is Status.ERROR:
            lines.append(f"{tag} {version}ERROR")
            lines.append(f"    {r.message}")
        else:
            lines.append(f"{tag} {version}{r.message}")
    return "\n".join(lines) + ("\n" if lines else "")


def render_json(results: Iterable[Result]) -> str:
    payload = {"tools": [dataclasses.asdict(r) for r in results]}
    return json.dumps(payload, indent=2)
