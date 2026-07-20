"""Small shared helpers for the isolated GitHub project packages."""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

import zipfile

from langchain_core.tools import ToolException


def as_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2)


def read_text(path: Path, limit: int = 10 * 1024 * 1024) -> str:
    if not path.is_file():
        raise ToolException(f"输入文件不存在：{path}")
    if path.stat().st_size > limit:
        raise ToolException("输入文件超过安全大小上限")
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise ToolException("输入文件不是 UTF-8 文本") from exc


def pdf_text(path: Path) -> list[dict[str, Any]]:
    try:
        from pypdf import PdfReader  # pyright: ignore[reportMissingImports]
    except ImportError as exc:
        raise ToolException("PDF 处理需要安装 pypdf") from exc
    return [{"page": index + 1, "text": page.extract_text() or ""} for index, page in enumerate(PdfReader(str(path)).pages)]


__all__ = ["Any", "Path", "ToolException", "as_json", "json", "pdf_text", "read_text", "re", "urllib", "urllib_error", "urllib_request", "zipfile"]

# Explicit aliases keep package-local adapters concise without hiding the
# standard-library dependency from static analyzers.
urllib_error = urllib.error
urllib_request = urllib.request
