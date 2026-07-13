from pydantic import Field

from internal.core.workflow.entities.node_entity import BaseNodeData
from internal.core.workflow.entities.variable_entity import VariableEntity, VariableType, VariableValueType


class LoopEndNodeData(BaseNodeData):
    """The visible, internal exit of a loop-body subgraph."""

    outputs: list[VariableEntity] = Field(default_factory=lambda: [
        VariableEntity(name="result", type=VariableType.OBJECT,
                       value=VariableEntity.Value(type=VariableValueType.GENERATED, content=None)),
    ])
