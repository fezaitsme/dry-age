from pathlib import Path

import pytest

from dry_age.atomic_write import write_text_atomic


def test_creates_new_file(tmp_path: Path):
    target = tmp_path / "out.toml"
    write_text_atomic(target, "hello\n")
    assert target.read_text() == "hello\n"


def test_creates_parent_directories(tmp_path: Path):
    target = tmp_path / "nested" / "dir" / "out.toml"
    write_text_atomic(target, "hi")
    assert target.read_text() == "hi"


def test_overwrites_existing_file(tmp_path: Path):
    target = tmp_path / "f.txt"
    target.write_text("old")
    write_text_atomic(target, "new")
    assert target.read_text() == "new"


def test_preserves_string_content_verbatim(tmp_path: Path):
    target = tmp_path / "f.txt"
    write_text_atomic(target, "a\r\nb\n")
    assert target.read_bytes() == b"a\r\nb\n"


def test_no_temp_file_left_on_success(tmp_path: Path):
    target = tmp_path / "f.txt"
    write_text_atomic(target, "ok")
    leftover = [p for p in tmp_path.iterdir() if p.name.startswith(".")]
    assert leftover == []


def test_temp_file_cleaned_on_write_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    target = tmp_path / "f.txt"

    import dry_age.atomic_write as aw

    def boom(*_a, **_kw):
        raise OSError("simulated")

    monkeypatch.setattr(aw.os, "replace", boom)
    with pytest.raises(OSError, match="simulated"):
        write_text_atomic(target, "x")

    leftover = [p for p in tmp_path.iterdir() if p.name.startswith(".")]
    assert leftover == []
