from dry_age.report import render_text
from dry_age.result import Result, Status


def _r(**kw) -> Result:
    base: dict[str, object] = dict(
        tool="uv",
        status=Status.OK,
        detected_version="0.10.8",
        min_version="0.7.0",
        config_path="/home/u/.config/uv/uv.toml",
        current_value=None,
        target_value="7 days",
        message="wrote exclude-newer",
    )
    base.update(kw)
    return Result(**base)  # type: ignore[arg-type]


def test_text_renders_one_line_per_tool():
    out = render_text([_r(tool="uv"), _r(tool="npm")])
    lines = out.strip().splitlines()
    assert len(lines) == 2
    assert lines[0].startswith("[uv] ")
    assert lines[1].startswith("[npm]")


def test_text_includes_version_and_message():
    out = render_text([_r(detected_version="0.10.8", message="wrote exclude-newer")])
    assert "0.10.8" in out
    assert "wrote exclude-newer" in out


def test_text_not_installed_omits_version():
    out = render_text(
        [
            _r(
                status=Status.NOT_INSTALLED,
                detected_version=None,
                message="uv is not installed",
            )
        ]
    )
    assert "uv is not installed" in out
    # No "v" version chip when not installed
    assert "vNone" not in out


def test_text_error_indents_message():
    out = render_text(
        [
            _r(
                status=Status.ERROR,
                message="permission denied: /home/u/.config/uv/uv.toml",
            )
        ]
    )
    lines = out.strip().splitlines()
    assert lines[0].startswith("[uv] ")
    assert "ERROR" in lines[0]
    # The detailed message appears on an indented second line
    assert any(
        line.startswith("    ") and "permission denied" in line for line in lines
    )


def test_text_empty_list():
    assert render_text([]) == ""


def test_text_no_trailing_newline():
    out = render_text([_r()])
    assert not out.endswith("\n")
    assert "wrote exclude-newer" in out
