import pytest
from packaging.version import Version

from dry_age.tools.base import Tool


def test_cannot_instantiate_abstract_tool():
    with pytest.raises(TypeError):
        Tool()  # type: ignore[abstract]


def test_subclass_must_implement_all_methods():
    class Incomplete(Tool):
        name = "x"
        min_supported_version = Version("0.0.0")
        setting_key = "k"

    with pytest.raises(TypeError):
        Incomplete()  # type: ignore[abstract]


def test_complete_subclass_instantiates():
    class Complete(Tool):
        name = "x"
        min_supported_version = Version("0.0.0")
        setting_key = "k"

        def detect_version(self):
            return None

        def config_path(self):
            from pathlib import Path

            return Path("/tmp/x")

        def read_current_value(self):
            return None

        def format_value(self, days):
            return str(days)

        def write_value(self, value):
            return None

    inst = Complete()
    assert inst.name == "x"
    assert inst.detect_version() is None
