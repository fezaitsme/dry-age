from packaging.version import Version

from dry_age.tools.poetry_tool import PoetryTool


def test_class_constants():
    assert PoetryTool.name == "poetry"
    assert PoetryTool.min_supported_version == Version("2.4.0")
    assert PoetryTool.setting_key == "solver.min-release-age"
