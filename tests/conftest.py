from subprocess import CompletedProcess

import pytest

import dry_age.process as proc


class FakeProcess:
    """Scripts `dry_age.process.run` calls by argv prefix.

    Tests register expected commands with `.expect(argv, stdout=..., returncode=...)`
    or `.missing(argv_prefix)` to simulate a missing binary.
    """

    def __init__(self) -> None:
        self._scripted: list[tuple[list[str], CompletedProcess[str] | None]] = []

    def expect(
        self,
        argv: list[str],
        *,
        stdout: str = "",
        stderr: str = "",
        returncode: int = 0,
    ) -> None:
        self._scripted.append(
            (
                argv,
                CompletedProcess(
                    args=argv, returncode=returncode, stdout=stdout, stderr=stderr
                ),
            )
        )

    def missing(self, argv: list[str]) -> None:
        self._scripted.append((argv, None))

    def __call__(self, cmd: list[str]) -> CompletedProcess[str] | None:
        for argv, response in self._scripted:
            if cmd[: len(argv)] == argv:
                return response
        raise AssertionError(f"unexpected process call: {cmd!r}")


@pytest.fixture
def fake_process(monkeypatch: pytest.MonkeyPatch) -> FakeProcess:
    fp = FakeProcess()
    monkeypatch.setattr(proc, "run", fp)
    return fp
