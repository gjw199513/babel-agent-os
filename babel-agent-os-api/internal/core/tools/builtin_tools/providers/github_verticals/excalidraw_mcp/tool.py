from __future__ import annotations

import json
from typing import Any

from langchain_core.tools import BaseTool, ToolException
from pydantic import BaseModel, Field

from .._common import as_json


class ExcalidrawInput(BaseModel):
    nodes_json: str = Field(description="节点数组 JSON，每项包含 id、label、x、y")
    edges_json: str = Field(default="[]", description="连线数组 JSON，每项包含 from、to")


class ExcalidrawTool(BaseTool):
    name: str = "github_excalidraw_diagram"
    description: str = "把节点和连线转换为最小 Excalidraw 文档 JSON。"
    args_schema: Any = ExcalidrawInput

    def _run(self, nodes_json: str, edges_json: str = "[]") -> str:
        try:
            nodes, edges = json.loads(nodes_json), json.loads(edges_json)
        except json.JSONDecodeError as exc:
            raise ToolException(f"节点或连线 JSON 无效：{exc}") from exc
        if not isinstance(nodes, list) or not isinstance(edges, list):
            raise ToolException("nodes_json 和 edges_json 必须是数组")
        if any(not isinstance(node, dict) for node in nodes) or any(not isinstance(edge, dict) for edge in edges):
            raise ToolException("节点和连线数组中的每一项必须是对象")
        node_ids = {str(node.get("id", f"node-{index}")) for index, node in enumerate(nodes)}
        if len(node_ids) != len(nodes):
            raise ToolException("节点 id 必须唯一")
        if any(str(edge.get("from")) not in node_ids or str(edge.get("to")) not in node_ids for edge in edges):
            raise ToolException("连线 from/to 必须引用已存在的节点 id")
        elements: list[dict[str, Any]] = []
        for index, node in enumerate(nodes):
            node_id = str(node.get("id", f"node-{index}"))
            x, y = float(node.get("x", index * 220)), float(node.get("y", 80))
            label = str(node.get("label", node_id))
            elements.extend([{"id": node_id, "type": "rectangle", "x": x, "y": y, "width": 180, "height": 70, "strokeColor": "#1e1e1e", "backgroundColor": "#e9ecef", "boundElements": []}, {"id": f"{node_id}-text", "type": "text", "x": x + 20, "y": y + 26, "text": label, "fontSize": 20, "containerId": node_id}])
        for index, edge in enumerate(edges):
            elements.append({"id": f"edge-{index}", "type": "arrow", "x": 0, "y": 0, "startBinding": {"elementId": str(edge.get("from"))}, "endBinding": {"elementId": str(edge.get("to"))}, "points": [[0, 0], [120, 0]]})
        return as_json({"type": "excalidraw", "version": 2, "source": "agentos-github-project-package", "elements": elements, "appState": {"viewBackgroundColor": "#ffffff"}, "files": {}})


def github_excalidraw_diagram(**_: object) -> BaseTool:
    return ExcalidrawTool()
