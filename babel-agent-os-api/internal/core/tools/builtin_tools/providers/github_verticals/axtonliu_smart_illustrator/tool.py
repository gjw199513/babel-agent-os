from __future__ import annotations

import json
import re
from typing import Any

from langchain_core.tools import BaseTool, ToolException
from pydantic import BaseModel, Field


class IllustrationPlanInput(BaseModel):
    markdown: str = Field(description="文章 Markdown")
    visual_style: str = Field(default="editorial", description="插图风格")


class IllustrationPlanTool(BaseTool):
    name: str = "github_illustration_plan"
    description: str = "从文章标题结构生成单一插图任务计划，不直接调用生图服务。"
    args_schema: Any = IllustrationPlanInput

    def _run(self, markdown: str, visual_style: str = "editorial") -> str:
        headings = re.findall(r"^#{1,3}\s+(.+)$", markdown, re.MULTILINE)
        if not headings:
            raise ToolException("Markdown 至少需要一个标题")
        plans = []
        for index, heading in enumerate(headings[:8], 1):
            engine = "mermaid" if re.search(r"流程|架构|关系|flow|architecture", heading, re.I) else "illustration"
            plans.append({"scene": index, "source_heading": heading.strip(), "engine": engine, "prompt": f"{visual_style} editorial illustration for: {heading.strip()}"})
        return json.dumps({"count": len(plans), "plans": plans}, ensure_ascii=False, indent=2)


def github_illustration_plan(**_: object) -> BaseTool:
    return IllustrationPlanTool()
