import dataclasses

import pytest

from dry_age.result import Result, Status


def test_status_values():
    assert Status.OK.value == "ok"
    assert Status.NO_OP.value == "no_op"
    assert Status.BLOCKED.value == "blocked"
    assert Status.UPGRADE_REQUIRED.value == "upgrade_required"
    assert Status.NOT_INSTALLED.value == "not_installed"
    assert Status.ERROR.value == "error"


def test_status_is_str():
    assert isinstance(Status.OK, str)
    assert Status.OK == "ok"


def test_result_is_frozen():
    r = Result(
        tool="uv",
        status=Status.OK,
        detected_version="0.10.8",
        min_version="0.7.0",
        config_path="/tmp/uv.toml",
        current_value=None,
        target_value="7 days",
        message="wrote exclude-newer",
    )
    with pytest.raises(dataclasses.FrozenInstanceError):
        r.message = "changed"  # type: ignore[misc]


def test_result_has_slots():
    r = Result(
        tool="uv",
        status=Status.OK,
        detected_version=None,
        min_version="0.7.0",
        config_path=None,
        current_value=None,
        target_value=None,
        message="",
    )
    assert not hasattr(r, "__dict__")
