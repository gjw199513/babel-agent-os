from __future__ import annotations

from typing import Any

from langchain_core.tools import BaseTool
from pydantic import BaseModel, Field


class PromptOptimizeInput(BaseModel):
    prompt: str = Field(description="原始提示词")
    objective: str = Field(description="提示词要达成的目标")
    constraints: str = Field(default="", description="额外约束")


class PromptOptimizerTool(BaseTool):
    name: str = "github_prompt_optimize"
    description: str = "把一个原始提示词整理为目标、输入、约束、输出格式明确的版本。"
    args_schema: Any = PromptOptimizeInput

    def _run(self, prompt: str, objective: str, constraints: str = "") -> str:
        if not prompt.strip() or not objective.strip():
            from langchain_core.tools import ToolException
            raise ToolException("prompt 和 objective 不能为空")
        return "\n".join(["## Role", "You are a precise assistant for the requested task.", "", "## Objective", objective.strip(), "", "## Input", prompt.strip(), "", "## Constraints", constraints.strip() or "- Do not invent missing facts.\n- State assumptions explicitly.", "", "## Output format", "Return the result in a structured format with a concise conclusion first."])


def github_prompt_optimize(**_: object) -> BaseTool:
    return PromptOptimizerTool()
