# pyright: reportIncompatibleVariableOverride=false, reportIncompatibleMethodOverride=false, reportReturnType=false
import time
from typing import Any, Optional

from langchain_core.runnables import RunnableConfig

from internal.core.workflow.entities.node_entity import NodeResult, NodeStatus
from internal.core.workflow.entities.workflow_entity import WorkflowState
from internal.core.workflow.nodes import BaseNode
from internal.core.workflow.utils.helper import extract_variables_from_state
from .human_in_loop_entity import HumanInLoopNodeData


class HumanInLoopNode(BaseNode):
    node_data: HumanInLoopNodeData

    def invoke(self, state: WorkflowState, config: Optional[RunnableConfig] = None) -> WorkflowState:
        started_at = time.perf_counter()
        inputs = extract_variables_from_state(self.node_data.inputs, state)
        configured = ((config or {}).get("configurable") or {}).get("human_decisions", {})
        decisions = configured or (state.get("inputs", {}) or {}).get("__human_decisions", {})
        has_decision = isinstance(decisions, dict) and str(self.node_data.id) in decisions
        decision: Any = decisions.get(str(self.node_data.id)) if has_decision else None
        approved = decision.get("approved") if isinstance(decision, dict) else decision
        request = {
            "node_id": str(self.node_data.id),
            "prompt": self.node_data.prompt,
            "action_summary": self.node_data.action_summary,
            "inputs": inputs,
        }
        decision_state = {str(self.node_data.id): approved} if has_decision else {}
        if approved is True:
            status = NodeStatus.SUCCEEDED
            outputs = {"approved": True, "decision": "approved", "request": request, "payload": inputs}
            human_pending = {}
        elif has_decision:
            # An explicit cancel is a safe terminal decision, not a second
            # waiting state. The graph routes it to its end boundary and skips
            # all downstream side-effect nodes.
            status = NodeStatus.SUCCEEDED
            outputs = {"approved": False, "decision": "cancelled", "request": request, "payload": inputs}
            human_pending = {}
        else:
            status = NodeStatus.WAITING
            outputs = {"approved": False, "decision": "pending", "request": request, "payload": inputs}
            human_pending = request
        return {
            "human_pending": human_pending,
            "human_decision": decision_state,
            "node_results": [NodeResult(
                node_data=self.node_data,
                status=status,
                inputs=inputs,
                outputs=outputs,
                latency=time.perf_counter() - started_at,
            )],
        }
