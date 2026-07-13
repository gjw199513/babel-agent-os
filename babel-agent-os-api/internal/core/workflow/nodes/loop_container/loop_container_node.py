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
from internal.core.workflow.nodes.code.code_node import CodeNode
from internal.core.workflow.utils.helper import extract_variables_from_state
from .loop_container_entity import LoopContainerNodeData


class LoopContainerNode(BaseNode):
    """Execute the container child graph, once per item or ``repeat_count`` times.

    New graphs are compiled from real child nodes. ``body_steps`` remains a
    compatibility fallback for drafts created before the container canvas.
    """

    node_data: LoopContainerNodeData
    _body_workflow: Optional[CompiledStateGraph] = PrivateAttr(default=None)
    _body_output_node_id: Optional[UUID] = PrivateAttr(default=None)

    def bind_body_workflow(self, workflow: CompiledStateGraph, output_node_id: UUID) -> None:
        self._body_workflow = workflow
        self._body_output_node_id = output_node_id

    def _read_body_output(self, state: dict[str, Any]) -> dict[str, Any]:
        """Read the terminal business node directly; body borders are not nodes."""
        if self._body_output_node_id is not None:
            for result in reversed(state.get("node_results", [])):
                if result.node_data.id == self._body_output_node_id:
                    return result.outputs
        output = state.get("outputs", {})
        return output if isinstance(output, dict) else {}

    @staticmethod
    def _read_path(value: Any, path: str) -> float:
        current = value
        for segment in (path or "score").split("."):
            if isinstance(current, dict):
                current = current.get(segment)
            else:
                current = getattr(current, segment, None)
        if isinstance(current, (int, float, str)):
            try:
                return float(current)
            except ValueError:
                pass
        return float("-inf")

    @staticmethod
    def _normalise_body_output(value: dict[str, Any]) -> dict[str, Any]:
        """Expose the loop-end result directly while retaining sibling outputs like score."""
        nested_result = value.get("result", value.get("output"))
        if isinstance(nested_result, dict):
            return {
                **nested_result,
                **{key: item for key, item in value.items() if key not in {"result", "output"}},
            }
        return value

    def invoke(self, state: WorkflowState, config: Optional[RunnableConfig] = None) -> WorkflowState:
        started_at = time.perf_counter()
        inputs = extract_variables_from_state(self.node_data.inputs, state)
        seed = inputs.get("seed")
        # ``loop_container`` means a fixed-count loop.  It must not silently
        # turn into a list iterator merely because the seed happens to be a
        # list; that is the responsibility of ``iteration_container``.
        # Keep the complete seed as the stable context for every round.
        items = [seed] * self.node_data.repeat_count
        results: list[dict[str, Any]] = []
        child_results: list[NodeResult] = []
        try:
            if self._body_workflow is None and not self.node_data.body_steps:
                raise ValueError("循环体缺少可执行的子画布")
            for index, item in enumerate(items):
                if self._body_workflow is not None:
                    body_state = self._body_workflow.invoke({"inputs": {
                        "seed": seed,
                        # ``item`` remains a compatibility alias for body
                        # code created before the explicit loop interface.
                        "item": item,
                        "index": index,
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
                        raise ValueError(f"循环体节点[{failed.node_data.title}]执行失败：{detail}")
                    output = self._read_body_output(body_state)
                    if not isinstance(output, dict):
                        raise ValueError("循环体出口必须返回对象")
                    results.append(self._normalise_body_output(output))
                    continue

                previous: Any = item
                for step in self.node_data.body_steps:
                    previous = CodeNode._execute_function(step.code, params={
                        "item": item,
                        "index": index,
                        "previous": previous,
                        "inputs": state.get("inputs", {}),
                    })
                    if not isinstance(previous, dict):
                        raise ValueError(f"循环体步骤[{step.title}]必须返回字典")
                results.append(previous)

            selected: Any = None
            if results:
                mode = self.node_data.selection_mode
                if mode == "first":
                    selected = results[0]
                elif mode == "last":
                    selected = results[-1]
                elif mode == "max_score":
                    selected = max(results, key=lambda item: self._read_path(item, self.node_data.score_path))
                elif mode == "min_score":
                    selected = min(results, key=lambda item: self._read_path(item, self.node_data.score_path))
            return {"node_results": [NodeResult(
                node_data=self.node_data,
                status=NodeStatus.SUCCEEDED,
                inputs=inputs,
                outputs={"outputs": results, "selected": selected},
                latency=time.perf_counter() - started_at,
            ), *child_results]}
        except Exception as exc:
            return {"node_results": [NodeResult(
                node_data=self.node_data,
                status=NodeStatus.FAILED,
                inputs=inputs,
                outputs={"outputs": results, "selected": None},
                latency=time.perf_counter() - started_at,
                error=f"循环体第{len(results) + 1}次执行失败：{exc}",
            ), *child_results]}
