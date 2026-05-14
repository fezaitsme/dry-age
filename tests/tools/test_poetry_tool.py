from packaging.version import Version

from dry_age.tools.poetry_tool import PoetryTool


def test_class_constants():
    assert PoetryTool.name == "poetry"
    assert PoetryTool.min_supported_version == Version("2.4.0")
    assert PoetryTool.setting_key == "solver.min-release-age"


def test_detect_version_parses_poetry_output(fake_process):
    fake_process.expect(["poetry", "--version"], stdout="Poetry (version 2.4.1)\n")
    assert PoetryTool().detect_version() == Version("2.4.1")


def test_detect_version_handles_local_version_suffix(fake_process):
    fake_process.expect(["poetry", "--version"], stdout="Poetry (version 2.4.1+abc)\n")
    assert PoetryTool().detect_version() == Version("2.4.1+abc")


def test_detect_version_returns_none_when_missing(fake_process):
    fake_process.missing(["poetry", "--version"])
    assert PoetryTool().detect_version() is None


def test_detect_version_returns_none_on_nonzero_exit(fake_process):
    fake_process.expect(["poetry", "--version"], stdout="", returncode=1)
    assert PoetryTool().detect_version() is None


def test_detect_version_returns_none_on_unparsable_output(fake_process):
    fake_process.expect(["poetry", "--version"], stdout="weird output\n")
    assert PoetryTool().detect_version() is None
