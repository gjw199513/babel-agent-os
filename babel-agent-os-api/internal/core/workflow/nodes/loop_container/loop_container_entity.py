"""A self-contained loop body for executable workflow drafts.

The legacy ``loop`` node references a separately published workflow.  This
node deliberately keeps its child steps in the parent graph so SOP previews,
test pages and the final workflow execute the same definition.  Children are
code steps for the MVP; nested loop containers are intentionally impossible.
"""
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from internal.core.workflow.entities.node_entity import BaseNodeData
from internal.core.workflow.entities.variable_entity import VariableEntity, VariableType, VariableValueType


class LoopBodyStep(BaseModel):
    id: str
    title: str = "循环体步骤"
    code: str

    @field_validator("id")
    @classmethod
    def validate_id(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("循环体步骤 id 不能为空")
        return value.strip()


class LoopContainerNodeData(BaseNodeData):
    """Executes its child graph repeatedly and optionally selects the best result."""

    inputs: list[VariableEntity] = Field(default_factory=lambda: [
        VariableEntity(
            name="seed",
            type=VariableType.OBJECT,
            value=VariableEntity.Value(type=VariableValueType.GENERATED, content=None),
        )
    ])
    outputs: list[VariableEntity] = Field(default_factory=lambda: [
        VariableEntity(name="outputs", type=VariableType.LIST_OBJECT,
                       value=VariableEntity.Value(type=VariableValueType.GENERATED, content=None)),
        VariableEntity(name="selected", type=VariableType.OBJECT,
                       value=VariableEntity.Value(type=VariableValueType.GENERATED, content=None)),
    ])
    repeat_count: int = Field(default=1, ge=1, le=100)
    # 兼容已经保存的旧草稿。新建循环体不再写入此字段，而是使用 parent_id
    # 指向本节点的一组真实工作流节点和边。
    body_steps: list[LoopBodyStep] = Field(default_factory=list, max_length=20)
    selection_mode: Literal["all", "first", "last", "max_score", "min_score"] = "all"
    score_path: str = "score"
    canvas_width: int = Field(default=920, ge=560, le=2400)
    canvas_height: int = Field(default=360, ge=240, le=1600)
    # 概览卡与独立循环体画布的相对布局属于画布信息，而非运行时依赖。
    # None 兼容历史草稿：前端会以概览卡下方作为初始位置。
    body_position: BaseNodeData.Position | None = None
