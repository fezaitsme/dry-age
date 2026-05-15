from dry_age.tools.base import Tool
from dry_age.tools.bun_tool import BunTool
from dry_age.tools.npm_tool import NpmTool
from dry_age.tools.poetry_tool import PoetryTool
from dry_age.tools.uv_tool import UvTool

REGISTRY: list[Tool] = [UvTool(), NpmTool(), PoetryTool(), BunTool()]

__all__ = ["REGISTRY", "BunTool", "NpmTool", "PoetryTool", "Tool", "UvTool"]
