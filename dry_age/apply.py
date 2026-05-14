from dry_age.result import Result, Status
from dry_age.tools.base import Tool


def apply_tool(
    tool: Tool,
    *,
    days: int,
    force: bool,
    dry_run: bool,
) -> Result:
    """Run the dry-age decision tree against a single Tool."""
    min_v = str(tool.min_supported_version)

    try:
        version = tool.detect_version()
    except Exception as exc:
        return _error(tool, min_v, f"failed to detect version: {exc}")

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
        return _error(
            tool, min_v, f"failed to resolve config path: {exc}", version=str(version)
        )

    try:
        current = tool.read_current_value()
    except Exception as exc:
        return _error(
            tool,
            min_v,
            f"failed to read {path}: {exc}",
            version=str(version),
            config_path=str(path),
        )

    target = tool.format_value(days)

    if current == target:
        return Result(
            tool=tool.name,
            status=Status.NO_OP,
            detected_version=str(version),
            min_version=min_v,
            config_path=str(path),
            current_value=current,
            target_value=target,
            message=f"{tool.setting_key} already {target}, unchanged",
        )

    if current is not None and not force:
        return Result(
            tool=tool.name,
            status=Status.BLOCKED,
            detected_version=str(version),
            min_version=min_v,
            config_path=str(path),
            current_value=current,
            target_value=target,
            message=(
                f"{tool.setting_key} is currently {current!r}; "
                f"re-run with --force to overwrite with {target!r}"
            ),
        )

    if dry_run:
        verb = "would overwrite" if current is not None else "would write"
        return Result(
            tool=tool.name,
            status=Status.OK,
            detected_version=str(version),
            min_version=min_v,
            config_path=str(path),
            current_value=current,
            target_value=target,
            message=f"{verb} {tool.setting_key} = {target!r} in {path}",
        )

    try:
        tool.write_value(target)
    except Exception as exc:
        return _error(
            tool,
            min_v,
            f"failed to write {path}: {exc}",
            version=str(version),
            config_path=str(path),
            current=current,
            target=target,
        )

    verb = "overwrote" if current is not None else "wrote"
    return Result(
        tool=tool.name,
        status=Status.OK,
        detected_version=str(version),
        min_version=min_v,
        config_path=str(path),
        current_value=current,
        target_value=target,
        message=f"{verb} {tool.setting_key} = {target!r} to {path}",
    )


def _error(
    tool: Tool,
    min_v: str,
    message: str,
    *,
    version: str | None = None,
    config_path: str | None = None,
    current: str | None = None,
    target: str | None = None,
) -> Result:
    return Result(
        tool=tool.name,
        status=Status.ERROR,
        detected_version=version,
        min_version=min_v,
        config_path=config_path,
        current_value=current,
        target_value=target,
        message=message,
    )
