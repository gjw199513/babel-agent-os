from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from langchain_core.tools import BaseTool
from pydantic import BaseModel, Field

from .._common import ToolException, as_json, read_text


class LiteParseInput(BaseModel):
    source_path: str = Field(description="本地 PDF、Markdown 或纯文本文件路径")


class LiteParseTool(BaseTool):
    name: str = "github_liteparse_document"
    description: str = "解析一个本地文档并按页或段落返回结构化文本块。"
    args_schema: Any = LiteParseInput

    def _run(self, source_path: str) -> str:
        path = Path(source_path).expanduser().resolve()
        if path.suffix.lower() == ".pdf":
            try:
                from pypdf import PdfReader  # pyright: ignore[reportMissingImports]
            except ImportError as exc:
                raise ToolException("解析 PDF 需要安装 pypdf") from exc
            pages = [{"page": index + 1, "text": page.extract_text() or ""} for index, page in enumerate(PdfReader(str(path)).pages)]
            return as_json({"source": str(path), "blocks": pages})
        text = read_text(path)
        blocks = [{"index": index + 1, "text": chunk.strip()} for index, chunk in enumerate(re.split(r"\n\s*\n", text)) if chunk.strip()]
        return as_json({"source": str(path), "blocks": blocks})


def github_liteparse_document(**_: object) -> BaseTool:
    return LiteParseTool()
