from subprocess import CompletedProcess
from typing import Any

import dry_age.process as proc


def test_run_returns_none_when_binary_missing(monkeypatch):
    monkeypatch.setattr(proc.shutil, "which", lambda _cmd: None)
    assert proc.run(["nope", "--version"]) is None


def test_run_invokes_resolved_binary(monkeypatch):
    captured: dict[str, Any] = {}

    def fake_which(cmd: str) -> str:
        assert cmd == "uv"
        return "/usr/bin/uv"

    def fake_run(argv, **kwargs):
        captured["argv"] = argv
        captured["kwargs"] = kwargs
        return CompletedProcess(
            args=argv, returncode=0, stdout="uv 0.10.8\n", stderr=""
        )

    monkeypatch.setattr(proc.shutil, "which", fake_which)
    monkeypatch.setattr(proc.subprocess, "run", fake_run)

    result = proc.run(["uv", "--version"])

    assert result is not None
    assert result.returncode == 0
    assert result.stdout == "uv 0.10.8\n"
    assert captured["argv"] == ["/usr/bin/uv", "--version"]
    assert captured["kwargs"]["capture_output"] is True
    assert captured["kwargs"]["text"] is True
    assert captured["kwargs"]["check"] is False
