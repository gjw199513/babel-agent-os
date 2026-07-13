# pyright: reportIncompatibleVariableOverride=false
from internal.core.workflow.nodes.loop_start.loop_start_node import LoopStartNode
from .iteration_start_entity import IterationStartNodeData


class IterationStartNode(LoopStartNode):
    """Publishes item/index/items to one iteration-body execution."""

    node_data: IterationStartNodeData
