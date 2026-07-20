from __future__ import annotations

import re
import zipfile
from pathlib import Path
from typing import Any

from langchain_core.tools import BaseTool, ToolException
from pydantic import BaseModel, Field

from .._common import as_json, pdf_text


class OfficePreviewInput(BaseModel):
    source_path: str = Field(description="docx、xlsx、pptx 或 PDF 文件路径")


class OfficePreviewTool(BaseTool):
    name: str = "github_office_preview"
    description: str = "识别 Office/PDF 文件并提取轻量预览文本。"
    args_schema: Any = OfficePreviewInput

    def _run(self, source_path: str) -> str:
        path = Path(source_path).expanduser().resolve()
        if not path.is_file():
            raise ToolException(f"输入文件不存在：{path}")
        suffix = path.suffix.lower()
        if suffix == ".pdf":
            try:
                pages = pdf_text(path)[:20]
            except Exception as exc:
                if isinstance(exc, ToolException):
                    raise
                raise ToolException(f"PDF 文件读取失败：{exc}") from exc
            return as_json({"kind": "pdf", "pages": pages})
        if suffix not in {".docx", ".xlsx", ".pptx"}:
            raise ToolException("只支持 docx、xlsx、pptx 或 PDF")
        try:
            with zipfile.ZipFile(path) as archive:
                candidates = [name for name in archive.namelist() if name.endswith(".xml") and ("document" in name or "sharedStrings" in name or "slide" in name)]
                snippets = []
                for name in candidates[:20]:
                    text = re.sub(r"<[^>]+>", " ", archive.read(name).decode("utf-8", errors="ignore"))
                    text = re.sub(r"\s+", " ", text).strip()
                    if text:
                        snippets.append({"part": name, "text": text[:2000]})
        except (OSError, zipfile.BadZipFile) as exc:
            raise ToolException(f"Office 文件读取失败：{exc}") from exc
        return as_json({"kind": suffix[1:], "parts": snippets})


def github_office_preview(**_: object) -> BaseTool:
    return OfficePreviewTool()
