"""Runtime implementation for the workflow variable assigner node."""

import time
from typing import Optional

from langchain_core.runnables import RunnableConfig

from internal.core.workflow.entities.node_entity import NodeResult, NodeStatus
from internal.core.workflow.entities.workflow_entity import WorkflowState
from internal.core.workflow.nodes import BaseNode
from internal.core.workflow.utils.helper import extract_variables_from_state

from .variable_assigner_entity import VariableAssignerNodeData


class VariableAssignerNode(BaseNode):
    """Materialize literal/reference assignments for downstream nodes."""

    node_data: VariableAssignerNodeData

    def invoke(
        self,
        state: WorkflowState,
        config: Optional[RunnableConfig] = None,
    ) -> WorkflowState:
        start_at = time.perf_counter()
        outputs = extract_variables_from_state(self.node_data.assignments, state)
        return {
            "node_results": [
                NodeResult(
                    node_data=self.node_data,
                    status=NodeStatus.SUCCEEDED,
                    inputs=outputs,
                    outputs=outputs,
                    latency=(time.perf_counter() - start_at),
                )
            ]
        }
