# pyright: reportIncompatibleVariableOverride=false, reportIncompatibleMethodOverride=false, reportReturnType=false
import time
from typing import Optional

from langchain_core.runnables import RunnableConfig

from internal.core.workflow.entities.node_entity import NodeResult, NodeStatus
from internal.core.workflow.entities.workflow_entity import WorkflowState
from internal.core.workflow.nodes import BaseNode
from .loop_start_entity import LoopStartNodeData


class LoopStartNode(BaseNode):
    """Publishes the current loop item and parent inputs to child nodes."""

    node_data: LoopStartNodeData

    def invoke(self, state: WorkflowState, config: Optional[RunnableConfig] = None) -> WorkflowState:
        started_at = time.perf_counter()
        inputs = state.get("inputs", {})
        outputs = {variable.name: inputs.get(variable.name) for variable in self.node_data.inputs}
        return {"node_results": [NodeResult(
            node_data=self.node_data,
            status=NodeStatus.SUCCEEDED,
            inputs=inputs,
            outputs=outputs,
            latency=time.perf_counter() - started_at,
        )]}
