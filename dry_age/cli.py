import argparse
import sys
from collections.abc import Sequence

from dry_age.apply import apply_tool
from dry_age.report import render_json, render_text
from dry_age.result import Result, Status
from dry_age.status import gather_status
from dry_age.tools import REGISTRY
from dry_age.tools.base import Tool


def _positive_int(raw: str) -> int:
    try:
        value = int(raw)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"{raw!r} is not an integer") from exc
    if value <= 0:
        raise argparse.ArgumentTypeError(f"--days must be > 0 (got {value})")
    return value


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="dry-age",
        description="Set the minimum age of packages installed by supported package managers.",
    )
    sub = parser.add_subparsers(dest="command")

    status = sub.add_parser(
        "status", help="Show detected tools, config paths, current values."
    )
    status.add_argument("--tools", help="Comma-separated list of tool names.")
    status.add_argument(
        "--json", action="store_true", help="Emit JSON instead of text."
    )

    apply_p = sub.add_parser(
        "apply", help="Apply the minimum-age setting to each supported tool."
    )
    apply_p.add_argument(
        "--days", required=True, type=_positive_int, help="Number of days."
    )
    apply_p.add_argument("--tools", help="Comma-separated list of tool names.")
    apply_p.add_argument(
        "--force", action="store_true", help="Overwrite an existing value."
    )
    apply_p.add_argument(
        "--dry-run", action="store_true", help="Don't write, just report."
    )
    apply_p.add_argument(
        "--json", action="store_true", help="Emit JSON instead of text."
    )

    return parser


def _select_tools(
    parser: argparse.ArgumentParser, names_csv: str | None
) -> list[Tool]:
    available = {t.name: t for t in REGISTRY}
    if names_csv is None:
        return list(REGISTRY)
    requested = [n.strip() for n in names_csv.split(",") if n.strip()]
    unknown = [n for n in requested if n not in available]
    if unknown:
        parser.error(
            f"unknown tool(s): {', '.join(unknown)} (available: {', '.join(available)})"
        )
    return [available[n] for n in requested]


def _exit_code(results: list[Result]) -> int:
    return 1 if any(r.status is Status.ERROR for r in results) else 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        # argparse raises SystemExit on usage errors; surface its code as int.
        return int(exc.code) if isinstance(exc.code, int) else 2

    if args.command is None:
        parser.print_help()
        return 0

    try:
        tools = _select_tools(parser, args.tools)
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else 2

    if args.command == "status":
        results = [gather_status(t) for t in tools]
    else:
        results = [
            apply_tool(t, days=args.days, force=args.force, dry_run=args.dry_run)
            for t in tools
        ]

    output = render_json(results) if args.json else render_text(results)
    sys.stdout.write(output)
    if output and not output.endswith("\n"):
        sys.stdout.write("\n")
    return _exit_code(results)
