from typing import Any

from pydantic import Field, field_validator

from internal.core.workflow.entities.node_entity import BaseNodeData, NodeType
from internal.core.workflow.entities.variable_entity import VariableEntity, VariableType, VariableValueType


class ImageComposerNodeData(BaseNodeData):
    """图片排版画板节点数据。"""

    node_type: NodeType = NodeType.IMAGE_COMPOSER
    project: dict[str, Any] = Field(default_factory=dict)
    inputs: list[VariableEntity] = Field(default_factory=list)
    outputs: list[VariableEntity] = Field(
        default_factory=lambda: [
            VariableEntity(name="data", type=VariableType.FILE, value={"type": VariableValueType.GENERATED})
        ]
    )

    @field_validator("outputs", mode="before")
    @classmethod
    def validate_outputs(cls, outputs: list[VariableEntity]):
        return [
            VariableEntity(name="data", type=VariableType.FILE, value={"type": VariableValueType.GENERATED})
        ]
