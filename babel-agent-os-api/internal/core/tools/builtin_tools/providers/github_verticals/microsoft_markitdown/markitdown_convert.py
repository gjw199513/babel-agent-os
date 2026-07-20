"""Narrow MarkItDown adapter: convert one local document to Markdown."""

from pathlib import Path
from typing import Any

from langchain_core.tools import BaseTool, ToolException
from pydantic import BaseModel, Field


class MarkItDownConvertInput(BaseModel):
    source_path: str = Field(description="待转换的本地文件路径")


def _fallback_convert(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix in {".md", ".markdown", ".txt", ".csv", ".json", ".xml"}:
        return path.read_text(encoding="utf-8")
    if suffix in {".html", ".htm"}:
        from bs4 import BeautifulSoup

        return BeautifulSoup(path.read_text(encoding="utf-8"), "html.parser").get_text("\n", strip=True)
    raise ToolException(
        "当前环境未安装 MarkItDown，上游适配器只提供纯文本/HTML/CSV/JSON/XML降级路径；"
        "请安装 markitdown 以转换办公文档或 PDF。"
    )


class MarkItDownConvertTool(BaseTool):
    name: str = "github_markitdown_convert"
    description: str = "将一个本地文档转换为供 Agent 使用的 Markdown 文本。"
    args_schema: Any = MarkItDownConvertInput

    def _run(self, source_path: str) -> str:
        path = Path(source_path).expanduser().resolve()
        if not path.is_file():
            raise ToolException(f"输入文件不存在：{path}")
        if path.stat().st_size > 50 * 1024 * 1024:
            raise ToolException("输入文件超过 50 MB 安全上限")
        try:
            from markitdown import MarkItDown  # pyright: ignore[reportMissingImports]

            return MarkItDown(enable_plugins=False).convert(str(path)).text_content
        except ImportError:
            return _fallback_convert(path)
        except Exception as upstream_error:
            raise ToolException(f"MarkItDown 转换失败：{upstream_error}") from upstream_error


def github_markitdown_convert(**_: object) -> BaseTool:
    return MarkItDownConvertTool()
