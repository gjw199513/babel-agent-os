"""Narrow Repomix-inspired adapter: pack a local codebase into Markdown."""

import fnmatch
import re
from typing import Any
from pathlib import Path

from langchain_core.tools import BaseTool, ToolException
from pydantic import BaseModel, Field


class CodebasePackInput(BaseModel):
    root_path: str = Field(description="待打包的代码目录")
    include: str = Field(default="", description="逗号分隔的文件 glob，留空表示全部文本文件")
    exclude: str = Field(default="", description="逗号分隔的排除 glob")
    max_file_bytes: int = Field(default=1_000_000, description="单文件最大字节数")


_SECRET = re.compile(r"(?i)(api[_-]?key|token|password|secret)\s*[:=]\s*['\"][^'\"]+['\"]")
_TEXT_SUFFIXES = {".py", ".ts", ".tsx", ".js", ".jsx", ".go", ".rs", ".java", ".md", ".yaml", ".yml", ".json", ".toml", ".sql", ".html", ".css"}


def _matches_any(relative: str, patterns: list[str]) -> bool:
    return any(fnmatch.fnmatch(relative, pattern) or fnmatch.fnmatch(relative, f"**/{pattern}") for pattern in patterns)


class CodebasePackTool(BaseTool):
    name: str = "github_codebase_pack"
    description: str = "把一个本地代码目录过滤并打包为单一 Markdown Agent 上下文。"
    args_schema: Any = CodebasePackInput

    def _run(self, root_path: str, include: str = "", exclude: str = "", max_file_bytes: int = 1_000_000) -> str:
        root = Path(root_path).expanduser().resolve()
        if not root.is_dir():
            raise ToolException(f"代码目录不存在：{root}")
        includes = [item.strip() for item in include.split(",") if item.strip()]
        excludes = [item.strip() for item in exclude.split(",") if item.strip()]
        blocks = [f"# Codebase context: {root.name}", ""]
        for path in sorted(root.rglob("*")):
            if not path.is_file() or any(part in {".git", "node_modules", "__pycache__", "dist", "build"} for part in path.parts):
                continue
            relative = path.relative_to(root).as_posix()
            if path.suffix.lower() not in _TEXT_SUFFIXES or (includes and not _matches_any(relative, includes)) or _matches_any(relative, excludes):
                continue
            if path.stat().st_size > max_file_bytes:
                continue
            try:
                content = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            content = _SECRET.sub(r"\1: '[REDACTED]'", content)
            blocks.extend([f"## {relative}", "", "```", content.rstrip(), "```", ""])
        return "\n".join(blocks).rstrip() + "\n"


def github_codebase_pack(**_: object) -> BaseTool:
    return CodebasePackTool()
