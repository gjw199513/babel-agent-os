from pydantic import Field

from internal.core.workflow.entities.node_entity import BaseNodeData
from internal.core.workflow.entities.variable_entity import VariableEntity, VariableType, VariableValueType


class HumanInLoopNodeData(BaseNodeData):
    prompt: str = Field(default="此操作将产生外部影响，是否继续执行？", min_length=1, max_length=1000)
    action_summary: str = ""
    inputs: list[VariableEntity] = Field(default_factory=list)
    outputs: list[VariableEntity] = Field(default_factory=lambda: [
        VariableEntity(name="approved", type=VariableType.BOOLEAN,
                       value=VariableEntity.Value(type=VariableValueType.GENERATED, content=None)),
        VariableEntity(name="request", type=VariableType.OBJECT,
                       value=VariableEntity.Value(type=VariableValueType.GENERATED, content=None)),
        VariableEntity(name="payload", type=VariableType.OBJECT,
                       value=VariableEntity.Value(type=VariableValueType.GENERATED, content=None)),
    ])
