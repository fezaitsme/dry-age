import os
import tempfile
from pathlib import Path


def write_text_atomic(target: Path, content: str) -> None:
    """Write `content` to `target` atomically.

    Uses a same-directory temp file + os.replace so the swap is atomic
    on both POSIX and Windows. The temp file is removed if anything
    raises before the replace lands.
    """
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=f".{target.name}.", dir=target.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
            f.write(content)
        os.replace(tmp, target)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
