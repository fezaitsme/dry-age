from dry_age.result import Result, Status
from dry_age.tools.base import Tool


def gather_status(tool: Tool) -> Result:
    """Read-only state gather for `dry-age status`."""
    min_v = str(tool.min_supported_version)

    try:
        version = tool.detect_version()
    except Exception as exc:
        return Result(
            tool=tool.name,
            status=Status.ERROR,
            detected_version=None,
            min_version=min_v,
            config_path=None,
            current_value=None,
            target_value=None,
            message=f"failed to detect version: {exc}",
        )

    if version is None:
        return Result(
            tool=tool.name,
            status=Status.NOT_INSTALLED,
            detected_version=None,
            min_version=min_v,
            config_path=None,
            current_value=None,
            target_value=None,
            message=f"{tool.name} is not installed",
        )

    if version < tool.min_supported_version:
        return Result(
            tool=tool.name,
            status=Status.UPGRADE_REQUIRED,
            detected_version=str(version),
            min_version=min_v,
            config_path=None,
            current_value=None,
            target_value=None,
            message=(
                f"{tool.name} {version} is below the minimum {min_v}; "
                f"upgrade to {min_v}+ to enable {tool.setting_key}"
            ),
        )

    try:
        path = tool.config_path()
    except Exception as exc:
        return Result(
            tool=tool.name,
            status=Status.ERROR,
            detected_version=str(version),
            min_version=min_v,
            config_path=None,
            current_value=None,
            target_value=None,
            message=f"failed to resolve config path: {exc}",
        )

    try:
        current = tool.read_current_value()
    except Exception as exc:
        return Result(
            tool=tool.name,
            status=Status.ERROR,
            detected_version=str(version),
            min_version=min_v,
            config_path=str(path),
            current_value=None,
            target_value=None,
            message=f"failed to read {path}: {exc}",
        )

    if current is None:
        message = f"{tool.setting_key} unset in {path}"
    else:
        message = f"{tool.setting_key} = {current!r} in {path}"

    return Result(
        tool=tool.name,
        status=Status.OK,
        detected_version=str(version),
        min_version=min_v,
        config_path=str(path),
        current_value=current,
        target_value=None,
        message=message,
    )
