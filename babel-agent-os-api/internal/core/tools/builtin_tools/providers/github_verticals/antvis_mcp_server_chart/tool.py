from __future__ import annotations

import html
import json
import math
from typing import Any

from langchain_core.tools import BaseTool
from pydantic import BaseModel, Field

from .._common import ToolException


class ChartInput(BaseModel):
    data_json: str = Field(description="JSON 数组，元素至少包含 label 和 value")
    chart_type: str = Field(default="bar", description="bar 或 line")
    width: int = Field(default=720, description="SVG 宽度")


class AntVChartTool(BaseTool):
    name: str = "github_antv_chart_generate"
    description: str = "把一组 label/value 数据生成单一 SVG 图表。"
    args_schema: Any = ChartInput

    def _run(self, data_json: str, chart_type: str = "bar", width: int = 720) -> str:
        try:
            rows = json.loads(data_json)
        except json.JSONDecodeError as exc:
            raise ToolException(f"数据 JSON 无效：{exc}") from exc
        if chart_type not in {"bar", "line"} or not isinstance(rows, list) or not rows:
            raise ToolException("当前只支持非空数组以及 bar/line 图表")
        if width < 320 or width > 2400:
            raise ToolException("SVG 宽度必须在 320 到 2400 之间")
        if any(not isinstance(item, dict) or "value" not in item for item in rows):
            raise ToolException("每个数据项必须是包含 value 的对象")
        try:
            values = [float(item["value"]) for item in rows]
        except (TypeError, ValueError) as exc:
            raise ToolException("value 必须是数字") from exc
        if any(not math.isfinite(value) for value in values):
            raise ToolException("value 必须是有限数字")
        if any(value < 0 for value in values):
            raise ToolException("当前窄化图表适配器只接受非负 value")
        max_value = max(values) or 1
        plot_h, base_y = 300, 360
        points = [(70 + index * max(1, (width - 120) / max(1, len(rows) - 1)), base_y - values[index] / max_value * plot_h, item.get("label", ""), values[index]) for index, item in enumerate(rows)]
        parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="430" viewBox="0 0 {width} 430"><rect width="100%" height="100%" fill="#101828"/><path d="M60 60V360H{width - 40}" stroke="#98A2B3"/>']
        if chart_type == "line":
            parts.append('<polyline fill="none" stroke="#7F56D9" stroke-width="4" points="' + " ".join(f"{x},{y}" for x, y, _, _ in points) + '"/>')
        for x, y, label, value in points:
            parts.append(f'<rect x="{x - 18:.1f}" y="{y:.1f}" width="36" height="{base_y - y:.1f}" fill="#7F56D9" rx="5"/>' if chart_type == "bar" else f'<circle cx="{x:.1f}" cy="{y:.1f}" r="6" fill="#F79009"/>')
            parts.append(f'<text x="{x:.1f}" y="390" fill="#F2F4F7" text-anchor="middle" font-size="12">{html.escape(str(label))}</text><text x="{x:.1f}" y="{y - 10:.1f}" fill="#F2F4F7" text-anchor="middle" font-size="12">{value:g}</text>')
        return "".join(parts) + "</svg>"


def github_antv_chart_generate(**_: object) -> BaseTool:
    return AntVChartTool()
