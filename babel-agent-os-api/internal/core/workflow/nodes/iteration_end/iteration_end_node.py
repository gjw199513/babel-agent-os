# pyright: reportIncompatibleVariableOverride=false
from internal.core.workflow.nodes.loop_end.loop_end_node import LoopEndNode
from .iteration_end_entity import IterationEndNodeData


class IterationEndNode(LoopEndNode):
    """Collects one iteration-body result for the outer iteration container."""

    node_data: IterationEndNodeData
