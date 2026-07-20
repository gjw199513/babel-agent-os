#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Regression tests for legacy and standard OpenAPI input formats."""
import json
from typing import Any, cast

from internal.core.tools.api_tools.entities import OpenAPISchema
from internal.service.tool_service import ToolService


def standard_schema() -> dict:
    return {
        "openapi": "3.0.3",
        "info": {"title": "Example API"},
        "servers": [{"url": "https://api.example.com/v1"}],
        "paths": {
            "/items/{item_id}": {
                "parameters": [{
                    "name": "item_id",
                    "in": "path",
                    "required": True,
                    "schema": {"type": "integer"},
                }],
                "get": {
                    "summary": "Get an item",
                    "parameters": [{
                        "name": "include_details",
                        "in": "query",
                        "schema": {"type": "boolean", "default": False},
                    }],
                },
                "post": {
                    "operationId": "update_item",
                    "description": "Update an item",
                    "requestBody": {
                        "required": True,
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "required": ["name"],
                                    "properties": {
                                        "name": {"type": "string"},
                                        "labels": {"type": "array", "items": {"type": "string"}},
                                    },
                                }
                            }
                        },
                    },
                },
            }
        },
    }


def test_standard_openapi_is_normalized_to_internal_contract():
    parsed = OpenAPISchema(**standard_schema())

    assert parsed.server == "https://api.example.com/v1"
    assert parsed.description == "Example API"
    assert parsed.paths["/items/{item_id}"]["get"]["operationId"] == "get_items_item_id"
    assert parsed.paths["/items/{item_id}"]["get"]["parameters"] == [
        {
            "name": "item_id",
            "in": "path",
            "description": "",
            "required": True,
            "type": "int",
        },
        {
            "name": "include_details",
            "in": "query",
            "description": "",
            "required": False,
            "type": "bool",
            "default": False,
        },
    ]
    assert parsed.paths["/items/{item_id}"]["post"]["parameters"] == [
        {
            "name": "item_id",
            "in": "path",
            "description": "",
            "required": True,
            "type": "int",
        },
        {
            "name": "name",
            "in": "request_body",
            "description": "",
            "required": True,
            "type": "str",
        },
        {
            "name": "labels",
            "in": "request_body",
            "description": "",
            "required": False,
            "type": "array",
            "items": {"type": "string"},
        },
    ]


def test_legacy_project_schema_remains_supported():
    parsed = OpenAPISchema(**{
        "server": "https://api.example.com",
        "description": "legacy",
        "paths": {
            "/ping": {
                "get": {
                    "description": "Ping",
                    "operationId": "ping",
                    "parameters": [],
                }
            }
        },
    })
    assert parsed.paths["/ping"]["get"]["operationId"] == "ping"


def test_tool_preview_uses_operation_id_as_name():
    service = ToolService(db=cast(Any, None), mcp_provider_manager=cast(Any, None))
    preview = service.validate("api", json.dumps(standard_schema()))

    assert [item["name"] for item in preview] == ["get_items_item_id", "update_item"]
