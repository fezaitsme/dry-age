import shutil
import subprocess
from subprocess import CompletedProcess


def run(cmd: list[str]) -> CompletedProcess[str] | None:
    resolved = shutil.which(cmd[0])
    if resolved is None:
        return None
    return subprocess.run(
        [resolved, *cmd[1:]],
        capture_output=True,
        text=True,
        check=False,
    )
