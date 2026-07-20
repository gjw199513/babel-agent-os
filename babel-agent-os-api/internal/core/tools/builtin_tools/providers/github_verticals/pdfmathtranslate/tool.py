from __future__ import annotations

import json
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from langchain_core.tools import BaseTool, ToolException
from pydantic import BaseModel, Field

from .._common import as_json, pdf_text


class PdfTranslateInput(BaseModel):
    source_path: str = Field(description="本地 PDF 路径")
    target_language: str = Field(description="目标语言")
    translator_endpoint: str = Field(default="", description="可选的内部翻译 API 地址")


class PdfTranslateTool(BaseTool):
    name: str = "github_pdf_translate"
    description: str = "提取 PDF 页面文本并调用显式翻译端点返回翻译结果。"
    args_schema: Any = PdfTranslateInput

    def _run(self, source_path: str, target_language: str, translator_endpoint: str = "") -> str:
        path = Path(source_path).expanduser().resolve()
        if not path.is_file():
            raise ToolException(f"输入文件不存在：{path}")
        if path.suffix.lower() != ".pdf":
            raise ToolException("source_path 必须是 PDF 文件")
        if not target_language.strip():
            raise ToolException("target_language 不能为空")
        pages = pdf_text(path)
        if not translator_endpoint:
            raise ToolException("需要显式提供 translator_endpoint；工具不会暗中调用外部翻译服务")
        if not translator_endpoint.startswith(("http://", "https://")):
            raise ToolException("translator_endpoint 只允许 http 或 https URL")
        translated = []
        for page in pages:
            request = urllib.request.Request(translator_endpoint, data=json.dumps({"text": page["text"], "target_language": target_language}).encode(), headers={"Content-Type": "application/json"}, method="POST")
            try:
                with urllib.request.urlopen(request, timeout=30) as response:
                    payload = json.loads(response.read().decode())
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
                raise ToolException(f"翻译请求失败：{exc}") from exc
            if not isinstance(payload, dict):
                raise ToolException("翻译服务返回格式无效：需要 JSON 对象")
            translated.append({"page": page["page"], "text": payload.get("translation", payload.get("text", ""))})
        return as_json({"source": str(path), "target_language": target_language, "pages": translated})


def github_pdf_translate(**_: object) -> BaseTool:
    return PdfTranslateTool()
