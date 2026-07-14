from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from internal.core.workflow.entities.node_entity import BaseNodeData
from internal.core.workflow.entities.variable_entity import VariableEntity, VariableType, VariableValueType
from internal.entity.chat_service_entity import DEFAULT_CHAT_SERVICE_CONFIG
from internal.exception import ValidateErrorException

ParameterType = Literal[
    "string",
    "number",
    "bool",
    "select",
    "array[string]",
    "array[number]",
    "array[object]",
]

PARAMETER_OUTPUT_TYPES: dict[str, VariableType] = {
    "string": VariableType.STRING,
    "number": VariableType.FLOAT,
    "bool": VariableType.BOOLEAN,
    "select": VariableType.STRING,
    "array[string]": VariableType.LIST_STRING,
    "array[number]": VariableType.LIST_FLOAT,
    "array[object]": VariableType.LIST_OBJECT,
}


class ParameterConfig(BaseModel):
    """One structured field the model must extract."""

    name: str
    type: ParameterType = "string"
    description: str = ""
    required: bool = False
    options: list[str] = Field(default_factory=list)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValidateErrorException("参数提取器字段名不能为空")
        if value in {"__reason", "__is_success"}:
            raise ValidateErrorException(f"参数提取器字段名[{value}]为保留字段")
        return value

    @model_validator(mode="after")
    def validate_options(self):
        if self.type == "select" and not self.options:
            raise ValidateErrorException(f"参数提取器选择字段[{self.name}]必须提供 options")
        if self.type != "select":
            self.options = []
        return self


class ParameterExtractorNodeData(BaseNodeData):
    """Dify-style structured parameter extraction node configuration."""

    inputs: list[VariableEntity] = Field(default_factory=list)
    outputs: list[VariableEntity] = Field(default_factory=list)
    parameters: list[ParameterConfig] = Field(default_factory=list)
    instruction: str = ""
    reasoning_mode: Literal["prompt"] = "prompt"
    language_model_config: dict[str, Any] = Field(
        alias="model_config",
        default_factory=lambda: DEFAULT_CHAT_SERVICE_CONFIG["model_config"],
    )

    @model_validator(mode="after")
    def build_outputs(self):
        self.outputs = [
            VariableEntity(
                name=parameter.name,
                type=PARAMETER_OUTPUT_TYPES[parameter.type],
                required=False,
                value={"type": VariableValueType.GENERATED},
                description=parameter.description,
            )
            for parameter in self.parameters
        ]
        return self

    def get_parameter_json_schema(self) -> dict[str, Any]:
        properties: dict[str, Any] = {}
        required: list[str] = []
        for parameter in self.parameters:
            if parameter.type in {"string", "select"}:
                schema_type = "string"
            elif parameter.type == "number":
                schema_type = "number"
            elif parameter.type == "bool":
                schema_type = "boolean"
            else:
                schema_type = "array"

            schema: dict[str, Any] = {
                "type": schema_type,
                "description": parameter.description,
            }
            if parameter.type.startswith("array["):
                nested_type = parameter.type[6:-1]
                schema["items"] = {"type": "number" if nested_type == "number" else nested_type}
            if parameter.type == "select":
                schema["enum"] = parameter.options
            properties[parameter.name] = schema
            if parameter.required:
                required.append(parameter.name)

        return {"type": "object", "properties": properties, "required": required}
