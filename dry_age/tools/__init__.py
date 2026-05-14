from dry_age.tools.base import Tool
from dry_age.tools.npm_tool import NpmTool
from dry_age.tools.poetry_tool import PoetryTool
from dry_age.tools.uv_tool import UvTool

REGISTRY: list[Tool] = [UvTool(), NpmTool(), PoetryTool()]

__all__ = ["REGISTRY", "NpmTool", "PoetryTool", "Tool", "UvTool"]
