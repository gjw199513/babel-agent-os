from pydantic import Field

from internal.core.workflow.entities.node_entity import BaseNodeData
from internal.core.workflow.entities.variable_entity import VariableEntity, VariableType, VariableValueType


class IterationStartNodeData(BaseNodeData):
    inputs: list[VariableEntity] = Field(default_factory=lambda: [
        VariableEntity(name="item", type=VariableType.OBJECT, required=False,
                       value=VariableEntity.Value(type=VariableValueType.GENERATED, content=None)),
        VariableEntity(name="index", type=VariableType.INT, required=False,
                       value=VariableEntity.Value(type=VariableValueType.GENERATED, content=None)),
        VariableEntity(name="items", type=VariableType.LIST_OBJECT, required=False,
                       value=VariableEntity.Value(type=VariableValueType.GENERATED, content=None)),
        VariableEntity(name="parent_inputs", type=VariableType.MAP, required=False,
                       value=VariableEntity.Value(type=VariableValueType.GENERATED, content=None)),
    ])
