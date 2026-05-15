from packaging.version import Version

from dry_age.tools.bun_tool import BunTool


def test_class_constants():
    assert BunTool.name == "bun"
    assert BunTool.min_supported_version == Version("1.3.0")
    assert BunTool.setting_key == "install.minimumReleaseAge"


def test_detect_version_parses_bun_output(fake_process):
    fake_process.expect(["bun", "--version"], stdout="1.3.0\n")
    assert BunTool().detect_version() == Version("1.3.0")


def test_detect_version_returns_none_when_missing(fake_process):
    fake_process.missing(["bun", "--version"])
    assert BunTool().detect_version() is None


def test_detect_version_returns_none_on_nonzero_exit(fake_process):
    fake_process.expect(["bun", "--version"], stdout="", returncode=1)
    assert BunTool().detect_version() is None


def test_detect_version_returns_none_on_unparsable_output(fake_process):
    fake_process.expect(["bun", "--version"], stdout="bun-1.3.0\n")
    assert BunTool().detect_version() is None
