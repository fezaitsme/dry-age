import json

from dry_age.report import render_json
from dry_age.result import Result, Status


def _r(**kw):  # type: ignore[no-untyped-def]
    base = dict(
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


def test_json_top_level_shape():
    data = json.loads(render_json([_r(tool="uv"), _r(tool="npm")]))
    assert list(data.keys()) == ["tools"]
    assert [t["tool"] for t in data["tools"]] == ["uv", "npm"]


def test_json_record_fields():
    data = json.loads(render_json([_r()]))
    record = data["tools"][0]
    assert record == {
        "tool": "uv",
        "status": "ok",
        "detected_version": "0.10.8",
        "min_version": "0.7.0",
        "config_path": "/home/u/.config/uv/uv.toml",
        "current_value": None,
        "target_value": "7 days",
        "message": "wrote exclude-newer",
    }


def test_json_empty_list():
    assert json.loads(render_json([])) == {"tools": []}


def test_json_status_uses_string_value():
    data = json.loads(render_json([_r(status=Status.UPGRADE_REQUIRED)]))
    assert data["tools"][0]["status"] == "upgrade_required"
