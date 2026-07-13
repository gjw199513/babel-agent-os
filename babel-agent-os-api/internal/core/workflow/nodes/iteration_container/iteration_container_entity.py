from pydantic import Field

from internal.core.workflow.entities.node_entity import BaseNodeData
from internal.core.workflow.entities.variable_entity import VariableEntity, VariableType, VariableValueType


class IterationContainerNodeData(BaseNodeData):
    """A Dify/Coze-style item iterator whose body is a local child graph."""

    inputs: list[VariableEntity] = Field(default_factory=lambda: [
        VariableEntity(
            name="items",
            type=VariableType.LIST_OBJECT,
            value=VariableEntity.Value(type=VariableValueType.GENERATED, content=None),
        )
    ])
    outputs: list[VariableEntity] = Field(default_factory=lambda: [
        VariableEntity(
            name="outputs",
            type=VariableType.LIST_OBJECT,
            value=VariableEntity.Value(type=VariableValueType.GENERATED, content=None),
        )
    ])
    # 当前运行时串行执行以维持 Workflow 的确定性；字段预留给后续并行调度器。
    parallelism: int = Field(default=1, ge=1, le=20)
    flatten_output: bool = False
    canvas_width: int = Field(default=920, ge=560, le=2400)
    canvas_height: int = Field(default=360, ge=240, le=1600)
    body_position: BaseNodeData.Position | None = None
