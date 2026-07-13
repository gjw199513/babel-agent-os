# pyright: reportIncompatibleVariableOverride=false, reportIncompatibleMethodOverride=false, reportReturnType=false
import time
from typing import Optional

from langchain_core.runnables import RunnableConfig

from internal.core.workflow.entities.node_entity import NodeResult, NodeStatus
from internal.core.workflow.entities.workflow_entity import WorkflowState
from internal.core.workflow.nodes import BaseNode
from internal.core.workflow.utils.helper import extract_variables_from_state
from .loop_end_entity import LoopEndNodeData


class LoopEndNode(BaseNode):
    """Collects child graph outputs for one loop iteration."""

    node_data: LoopEndNodeData

    def invoke(self, state: WorkflowState, config: Optional[RunnableConfig] = None) -> WorkflowState:
        started_at = time.perf_counter()
        outputs = extract_variables_from_state(self.node_data.outputs, state)
        return {"outputs": outputs, "node_results": [NodeResult(
            node_data=self.node_data,
            status=NodeStatus.SUCCEEDED,
            inputs={},
            outputs=outputs,
            latency=time.perf_counter() - started_at,
        )]}
