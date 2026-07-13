# pyright: reportIncompatibleVariableOverride=false, reportIncompatibleMethodOverride=false, reportReturnType=false
import time
from typing import Any, Optional
from uuid import UUID

from langchain_core.runnables import RunnableConfig
from langgraph.graph.state import CompiledStateGraph
from pydantic import PrivateAttr

from internal.core.workflow.entities.node_entity import NodeResult, NodeStatus
from internal.core.workflow.entities.workflow_entity import WorkflowState
from internal.core.workflow.nodes import BaseNode
from internal.core.workflow.utils.helper import extract_variables_from_state
from .iteration_container_entity import IterationContainerNodeData


class IterationContainerNode(BaseNode):
    """Execute the persisted iteration-body subgraph once per input item."""

    node_data: IterationContainerNodeData
    _body_workflow: Optional[CompiledStateGraph] = PrivateAttr(default=None)
    _body_output_node_id: Optional[UUID] = PrivateAttr(default=None)

    def bind_body_workflow(self, workflow: CompiledStateGraph, output_node_id: UUID) -> None:
        self._body_workflow = workflow
        self._body_output_node_id = output_node_id

    def _read_body_output(self, state: dict[str, Any]) -> dict[str, Any]:
        if self._body_output_node_id is not None:
            for result in reversed(state.get("node_results", [])):
                if result.node_data.id == self._body_output_node_id:
                    return result.outputs
        output = state.get("outputs", {})
        return output if isinstance(output, dict) else {}

    @staticmethod
    def _normalise_body_output(value: dict[str, Any]) -> Any:
        """Expose a body's business result without losing list-shaped output.

        A child canvas commonly returns an object (``result``/``output``), but
        batch expansion workflows deliberately return a list for each input
        item.  Keeping that list intact is required for ``flatten_output`` to
        have an observable effect.
        """
        result = value.get("result", value.get("output"))
        if isinstance(result, dict):
            return {
                **result,
                **{key: item for key, item in value.items() if key not in {"result", "output"}},
            }
        if isinstance(result, list):
            return result
        return value

    def invoke(self, state: WorkflowState, config: Optional[RunnableConfig] = None) -> WorkflowState:
        started_at = time.perf_counter()
        inputs = extract_variables_from_state(self.node_data.inputs, state)
        items = inputs.get("items")
        results: list[Any] = []
        child_results: list[NodeResult] = []
        if not isinstance(items, list):
            return {"node_results": [NodeResult(
                node_data=self.node_data,
                status=NodeStatus.FAILED,
                inputs=inputs,
                outputs={"outputs": []},
                latency=time.perf_counter() - started_at,
                error="迭代体输入 items 必须是列表",
            )]}
        if self._body_workflow is None:
            return {"node_results": [NodeResult(
                node_data=self.node_data,
                status=NodeStatus.FAILED,
                inputs=inputs,
                outputs={"outputs": []},
                latency=time.perf_counter() - started_at,
                error="迭代体缺少可执行的子画布",
            )]}
        try:
            for index, item in enumerate(items):
                body_state = self._body_workflow.invoke({"inputs": {
                    "item": item,
                    "index": index,
                    "items": items,
                    "parent_inputs": state.get("inputs", {}),
                }}, config=config)
                current_child_results = body_state.get("node_results", [])
                child_results.extend(current_child_results)
                failed = next(
                    (result for result in current_child_results if result.status == NodeStatus.FAILED),
                    None,
                )
                if failed is not None:
                    detail = failed.error or "未返回可用输出"
                    raise ValueError(f"迭代体节点[{failed.node_data.title}]执行失败：{detail}")
                output = self._read_body_output(body_state)
                if not isinstance(output, dict):
                    raise ValueError("迭代体出口必须返回对象")
                results.append(self._normalise_body_output(output))
            if self.node_data.flatten_output and all(isinstance(item, list) for item in results):
                results = [value for item in results for value in item]
            return {"node_results": [NodeResult(
                node_data=self.node_data,
                status=NodeStatus.SUCCEEDED,
                inputs=inputs,
                outputs={"outputs": results},
                latency=time.perf_counter() - started_at,
            ), *child_results]}
        except Exception as exc:
            return {"node_results": [NodeResult(
                node_data=self.node_data,
                status=NodeStatus.FAILED,
                inputs=inputs,
                outputs={"outputs": results},
                latency=time.perf_counter() - started_at,
                error=f"迭代体第{len(results) + 1}项执行失败：{exc}",
            ), *child_results]}
