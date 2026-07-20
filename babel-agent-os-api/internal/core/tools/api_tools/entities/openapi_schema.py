#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""OpenAPI input models and normalization helpers.

The first version of Babel accepted a small project-specific subset of
OpenAPI.  Existing records still use that shape, so the parser keeps it as a
supported input while normalizing standard OpenAPI 3 documents into the same
internal representation.
"""
from copy import deepcopy
from enum import Enum
import re
from typing import Any

from pydantic import BaseModel, Field, field_validator, model_validator

from internal.exception import ValidateErrorException


class ParameterType(str, Enum):
    """参数支持的类型"""
    STR = "str"
    INT = "int"
    FLOAT = "float"
    BOOL = "bool"
    ARRAY = "array"
    OBJECT = "object"


ParameterTypeMap = {
    ParameterType.STR: str,
    ParameterType.INT: int,
    ParameterType.FLOAT: float,
    ParameterType.BOOL: bool,
    ParameterType.ARRAY: list,
    ParameterType.OBJECT: dict,
}


class ParameterIn(str, Enum):
    """参数支持存放的位置"""
    PATH = "path"
    QUERY = "query"
    HEADER = "header"
    COOKIE = "cookie"
    REQUEST_BODY = "request_body"


HTTP_METHODS = {"get", "put", "post", "delete", "patch", "head", "options", "trace"}
JSON_TYPE_MAP = {
    "string": ParameterType.STR.value,
    "integer": ParameterType.INT.value,
    "number": ParameterType.FLOAT.value,
    "boolean": ParameterType.BOOL.value,
    "array": ParameterType.ARRAY.value,
    "object": ParameterType.OBJECT.value,
}


class OpenAPISchema(BaseModel):
    """Babel 内部使用的 OpenAPI 工具结构。"""
    server: str = Field(default="", validate_default=True, description="工具提供者的服务基础地址")
    description: str = Field(default="", validate_default=True, description="工具提供者的描述信息")
    paths: dict[str, dict] = Field(default_factory=dict, validate_default=True, description="工具提供者的路径参数字典")

    @model_validator(mode="before")
    @classmethod
    def normalize_standard_document(cls, data: Any) -> Any:
        """将标准 OpenAPI 3/Swagger 2 文档转成旧版内部结构。"""
        if not isinstance(data, dict):
            return data
        if "openapi" in data:
            return cls._normalize_openapi3(data)
        if data.get("swagger") == "2.0":
            return cls._normalize_swagger2(data)
        return data

    @classmethod
    def _normalize_openapi3(cls, document: dict[str, Any]) -> dict[str, Any]:
        info = document.get("info") or {}
        if not isinstance(info, dict):
            raise ValidateErrorException("OpenAPI中的info必须是对象")

        server = cls._server_url(document)
        paths = document.get("paths")
        if not isinstance(paths, dict) or not paths:
            raise ValidateErrorException("OpenAPI中的paths不能为空且必须为对象")

        normalized_paths: dict[str, dict] = {}
        operation_ids: set[str] = set()
        for path, raw_path_item in paths.items():
            path_item = cls._resolve_ref(raw_path_item, document)
            if not isinstance(path_item, dict):
                raise ValidateErrorException(f"OpenAPI路径{path}必须是对象")

            path_parameters = path_item.get("parameters", [])
            if not isinstance(path_parameters, list):
                raise ValidateErrorException(f"OpenAPI路径{path}的parameters必须是列表")

            for method, raw_operation in path_item.items():
                if method not in HTTP_METHODS:
                    continue
                operation = cls._resolve_ref(raw_operation, document)
                if not isinstance(operation, dict):
                    raise ValidateErrorException(f"OpenAPI接口{method.upper()} {path}必须是对象")

                operation_id = str(operation.get("operationId") or "").strip()
                if not operation_id:
                    operation_id = cls._generated_operation_id(method, path, operation_ids)
                if operation_id in operation_ids:
                    raise ValidateErrorException(f"operationId必须唯一，{operation_id}出现重复")
                operation_ids.add(operation_id)

                parameters = cls._normalize_parameters(
                    [*path_parameters, *(operation.get("parameters") or [])], document
                )
                parameters.extend(cls._normalize_request_body(operation.get("requestBody"), document))
                normalized_paths.setdefault(path, {})[method] = {
                    "description": operation.get("description") or operation.get("summary") or operation_id,
                    "operationId": operation_id,
                    "parameters": parameters,
                }

        if not operation_ids:
            raise ValidateErrorException("OpenAPI中的paths没有可用的HTTP接口")
        return {
            "server": server,
            "description": info.get("description") or info.get("title") or "",
            "paths": normalized_paths,
        }

    @classmethod
    def _normalize_swagger2(cls, document: dict[str, Any]) -> dict[str, Any]:
        """兼容仍在使用的 Swagger 2.0 文档。"""
        schemes = document.get("schemes") or ["https"]
        host = str(document.get("host") or "").strip()
        base_path = str(document.get("basePath") or "").strip()
        if not host:
            raise ValidateErrorException("Swagger 2.0缺少host，无法确定服务地址")
        server = f"{schemes[0]}://{host}{base_path}".rstrip("/")
        converted = deepcopy(document)
        converted["openapi"] = "3.0.0"
        converted["servers"] = [{"url": server}]
        converted["info"] = document.get("info") or {"title": "Swagger API"}
        converted["paths"] = document.get("paths") or {}
        return cls._normalize_openapi3(converted)

    @classmethod
    def _server_url(cls, document: dict[str, Any]) -> str:
        legacy_server = document.get("server")
        if isinstance(legacy_server, str) and legacy_server.strip():
            return legacy_server.strip().rstrip("/")

        servers = document.get("servers") or []
        if not isinstance(servers, list) or not servers or not isinstance(servers[0], dict):
            raise ValidateErrorException("OpenAPI缺少servers，无法确定服务地址")
        server = servers[0]
        url = server.get("url")
        if not isinstance(url, str) or not url.strip():
            raise ValidateErrorException("OpenAPI的servers.url不能为空且必须为字符串")
        url = url.strip()
        variables = server.get("variables") or {}
        if isinstance(variables, dict):
            for name, variable in variables.items():
                if isinstance(variable, dict) and variable.get("default") is not None:
                    url = url.replace("{" + str(name) + "}", str(variable["default"]))
        return url.rstrip("/")

    @classmethod
    def _normalize_parameters(cls, raw_parameters: list[Any], document: dict[str, Any]) -> list[dict[str, Any]]:
        parameters: dict[tuple[str, str], dict[str, Any]] = {}
        for raw_parameter in raw_parameters:
            parameter = cls._resolve_ref(raw_parameter, document)
            if not isinstance(parameter, dict):
                raise ValidateErrorException("OpenAPI参数必须是对象")
            location = parameter.get("in")
            name = parameter.get("name")
            if not isinstance(location, str) or not isinstance(name, str) or not name:
                raise ValidateErrorException("OpenAPI参数必须包含name和in")
            if location not in {"path", "query", "header", "cookie"}:
                raise ValidateErrorException(f"OpenAPI参数位置不支持：{location}")
            schema = cls._parameter_schema(parameter, document)
            normalized = cls._parameter_from_schema(
                name=name,
                location=location,
                schema=schema,
                description=parameter.get("description") or "",
                required=bool(parameter.get("required", location == "path")),
            )
            parameters[(location, name)] = normalized
        return list(parameters.values())

    @classmethod
    def _normalize_request_body(cls, raw_request_body: Any, document: dict[str, Any]) -> list[dict[str, Any]]:
        if raw_request_body is None:
            return []
        request_body = cls._resolve_ref(raw_request_body, document)
        if not isinstance(request_body, dict):
            raise ValidateErrorException("OpenAPI的requestBody必须是对象")
        content = request_body.get("content") or {}
        if not isinstance(content, dict) or not content:
            raise ValidateErrorException("OpenAPI的requestBody.content不能为空且必须为对象")
        media_type = next((item for item in content if item == "application/json"), None)
        media_type = media_type or next((item for item in content if item.endswith("+json")), None)
        media_type = media_type or next(iter(content))
        media = content.get(media_type) or {}
        schema = cls._resolve_ref((media or {}).get("schema") or {}, document)
        if not isinstance(schema, dict):
            schema = {}
        description = request_body.get("description") or ""
        required_properties = set(schema.get("required") or [])
        properties = schema.get("properties") or {}
        if isinstance(properties, dict) and properties:
            return [
                cls._parameter_from_schema(
                    name=name,
                    location=ParameterIn.REQUEST_BODY.value,
                    schema=cls._resolve_ref(property_schema, document),
                    description=(property_schema or {}).get("description") or description,
                    required=bool(request_body.get("required", False) and name in required_properties),
                )
                for name, property_schema in properties.items()
            ]
        return [cls._parameter_from_schema(
            name="body",
            location=ParameterIn.REQUEST_BODY.value,
            schema=schema,
            description=description,
            required=bool(request_body.get("required", False)),
        )]

    @classmethod
    def _parameter_schema(cls, parameter: dict[str, Any], document: dict[str, Any]) -> dict[str, Any]:
        schema = parameter.get("schema")
        if schema is None and isinstance(parameter.get("content"), dict):
            content = parameter["content"]
            media = content.get("application/json") or next(iter(content.values()), {})
            schema = media.get("schema") if isinstance(media, dict) else {}
        schema = cls._resolve_ref(schema or {}, document)
        return schema if isinstance(schema, dict) else {}

    @classmethod
    def _parameter_from_schema(
            cls,
            name: str,
            location: str,
            schema: dict[str, Any],
            description: str,
            required: bool,
    ) -> dict[str, Any]:
        json_type = schema.get("type", "string")
        if isinstance(json_type, list):
            json_type = next((item for item in json_type if item != "null"), "string")
        parameter = {
            "name": name,
            "in": location,
            "description": description or schema.get("description", ""),
            "required": required,
            "type": JSON_TYPE_MAP.get(json_type, ParameterType.STR.value),
        }
        for key in ("default", "enum", "example", "examples"):
            if key in schema:
                parameter[key] = schema[key]
        if schema.get("items"):
            parameter["items"] = schema["items"]
        return parameter

    @classmethod
    def _generated_operation_id(cls, method: str, path: str, used: set[str]) -> str:
        slug = re.sub(r"[^a-zA-Z0-9]+", "_", path).strip("_") or "root"
        base = f"{method}_{slug}"
        candidate = base
        index = 2
        while candidate in used:
            candidate = f"{base}_{index}"
            index += 1
        return candidate

    @staticmethod
    def _resolve_ref(value: Any, document: dict[str, Any], seen: set[str] | None = None) -> Any:
        if not isinstance(value, dict) or "$ref" not in value:
            return value
        reference = value["$ref"]
        if not isinstance(reference, str) or not reference.startswith("#/"):
            return value
        seen = seen or set()
        if reference in seen:
            raise ValidateErrorException(f"OpenAPI引用存在循环：{reference}")
        current: Any = document
        for part in reference[2:].split("/"):
            part = part.replace("~1", "/").replace("~0", "~")
            if not isinstance(current, dict) or part not in current:
                raise ValidateErrorException(f"OpenAPI引用不存在：{reference}")
            current = current[part]
        resolved = OpenAPISchema._resolve_ref(deepcopy(current), document, seen | {reference})
        siblings = {key: item for key, item in value.items() if key != "$ref"}
        if isinstance(resolved, dict) and siblings:
            resolved.update(siblings)
        return resolved

    @field_validator("server", mode="before")
    @classmethod
    def validate_server(cls, server: str) -> str:
        if server is None or server == "":
            raise ValidateErrorException("server不能为空且为字符串")
        if not isinstance(server, str):
            raise ValidateErrorException("server不能为空且为字符串")
        return server

    @field_validator("description", mode="before")
    @classmethod
    def validate_description(cls, description: str) -> str:
        if description is None or description == "":
            raise ValidateErrorException("description不能为空且为字符串")
        if not isinstance(description, str):
            raise ValidateErrorException("description不能为空且为字符串")
        return description

    @field_validator("paths", mode="before")
    @classmethod
    def validate_paths(cls, paths: dict[str, dict]) -> dict[str, dict]:
        if not paths or not isinstance(paths, dict):
            raise ValidateErrorException("openapi_schema中的paths不能为空且必须为字典")

        extra_paths = {}
        operation_ids = set()
        for path, path_item in paths.items():
            if not isinstance(path_item, dict):
                raise ValidateErrorException("paths中的每一个路径必须是字典")
            for method, operation in path_item.items():
                if method not in HTTP_METHODS:
                    continue
                if not isinstance(operation, dict):
                    raise ValidateErrorException("接口定义必须为字典")
                description = operation.get("description")
                operation_id = operation.get("operationId")
                if not isinstance(description, str):
                    raise ValidateErrorException("description不能为空且为字符串")
                if not isinstance(operation_id, str) or not operation_id:
                    raise ValidateErrorException("operationId不能为空且为字符串")
                if operation_id in operation_ids:
                    raise ValidateErrorException(f"operationId必须唯一，{operation_id}出现重复")
                operation_ids.add(operation_id)

                parameters = operation.get("parameters", [])
                if not isinstance(parameters, list):
                    raise ValidateErrorException("parameters必须是列表或者为空")
                normalized_parameters = []
                for parameter in parameters:
                    if not isinstance(parameter, dict):
                        raise ValidateErrorException("parameter必须为字典")
                    if not isinstance(parameter.get("name"), str) or not parameter.get("name"):
                        raise ValidateErrorException("parameter.name参数必须为字符串且不为空")
                    if not isinstance(parameter.get("description"), str):
                        raise ValidateErrorException("parameter.description参数必须为字符串且不为空")
                    if not isinstance(parameter.get("required"), bool):
                        raise ValidateErrorException("parameter.required参数必须为布尔值且不为空")
                    if parameter.get("in") not in {item.value for item in ParameterIn}:
                        raise ValidateErrorException(
                            f"parameter.in参数必须为{'/'.join([item.value for item in ParameterIn])}"
                        )
                    if parameter.get("type") not in {item.value for item in ParameterType}:
                        raise ValidateErrorException(
                            f"parameter.type参数必须为{'/'.join([item.value for item in ParameterType])}"
                        )
                    normalized_parameters.append(parameter)

                extra_paths.setdefault(path, {})[method] = {
                    "description": description,
                    "operationId": operation_id,
                    "parameters": normalized_parameters,
                }
        if not operation_ids:
            raise ValidateErrorException("openapi_schema中的paths没有可用的HTTP接口")
        return extra_paths
