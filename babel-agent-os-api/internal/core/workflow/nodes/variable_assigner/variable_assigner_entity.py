"""Entities for the workflow variable assigner node."""

from pydantic import Field, model_validator

from internal.core.workflow.entities.node_entity import BaseNodeData
from internal.core.workflow.entities.variable_entity import VariableEntity, VariableValueType


class VariableAssignerNodeData(BaseNodeData):
    """Assign literal or referenced values to named workflow variables."""

    assignments: list[VariableEntity] = Field(default_factory=list)
    inputs: list[VariableEntity] = Field(default_factory=list)
    outputs: list[VariableEntity] = Field(default_factory=list)

    @model_validator(mode="after")
    def build_outputs(self) -> "VariableAssignerNodeData":
        self.inputs = self.assignments
        self.outputs = [
            VariableEntity(
                name=assignment.name,
                description=assignment.description,
                required=False,
                type=assignment.type,
                value={"type": VariableValueType.GENERATED},
            )
            for assignment in self.assignments
        ]
        return self
