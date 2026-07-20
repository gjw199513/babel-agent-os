from __future__ import annotations

import difflib
import json
from typing import Any

from langchain_core.tools import BaseTool, ToolException
from pydantic import BaseModel, Field

from .._common import as_json


class FuseInput(BaseModel):
    items_json: str = Field(description="字符串数组 JSON")
    query: str = Field(description="模糊查询词")
    limit: int = Field(default=10, description="最多返回数量")


class FuseTool(BaseTool):
    name: str = "github_fuzzy_search"
    description: str = "对小规模字符串数组执行模糊搜索并按相关度排序。"
    args_schema: Any = FuseInput

    def _run(self, items_json: str, query: str, limit: int = 10) -> str:
        try:
            items = json.loads(items_json)
        except json.JSONDecodeError as exc:
            raise ToolException(f"items_json 无效：{exc}") from exc
        if not isinstance(items, list) or not items or not query.strip():
            raise ToolException("items_json 必须是非空查询数组")
        if limit < 1 or limit > 100:
            raise ToolException("limit 必须在 1 到 100 之间")
        needle = query.casefold()
        ranked = []
        for item in items:
            text = str(item)
            score = difflib.SequenceMatcher(None, needle, text.casefold()).ratio()
            if needle in text.casefold():
                score += 0.35
            ranked.append({"item": item, "score": round(min(score, 1.0), 4)})
        ranked.sort(key=lambda row: row["score"], reverse=True)
        return as_json(ranked[:limit])


def github_fuzzy_search(**_: object) -> BaseTool:
    return FuseTool()
