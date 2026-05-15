from packaging.version import Version

from dry_age.tools.bun_tool import BunTool


def test_class_constants():
    assert BunTool.name == "bun"
    assert BunTool.min_supported_version == Version("1.3.0")
    assert BunTool.setting_key == "install.minimumReleaseAge"
