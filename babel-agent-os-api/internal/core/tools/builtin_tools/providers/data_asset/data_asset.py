#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Workflow 数据资产工具：查询与 create-if-missing + append。"""
import warnings
from typing import Any, Optional, Type
from uuid import UUID

from langchain_core.tools import BaseTool
from pydantic import BaseModel, Field

from internal.lib.helper import add_attribute


with warnings.catch_warnings():
    warnings.filterwarnings(
        "ignore",
        message=r'Field name "schema" in "DataAssetAppendArgs" shadows an attribute in parent "BaseModel"',
        category=UserWarning,
    )

    class DataAssetAppendArgs(BaseModel):
        table_name: str = Field(description="用户数据表名称")
        rows: list[dict[str, Any]] = Field(description="需要追加的结构化记录")
        schema: Optional[list[dict[str, Any]]] = Field(default=None, description="首次创建表时使用的字段 schema")
        idempotency_key: str = Field(default="", description="可选幂等键")


class DataAssetQueryArgs(BaseModel):
    table_name: str = Field(description="用户数据表名称")
    filters: dict[str, Any] = Field(default_factory=dict, description="按字段等值筛选")
    limit: int = Field(default=50, description="最多返回记录数")


class _AccountProxy:
    def __init__(self, account_id: str):
        self.id = UUID(str(account_id))


class DataAssetAppendTool(BaseTool):
    name: str = "data_asset_append"
    description: str = "将结构化记录追加到当前用户数据表；表不存在时按 schema 自动创建"
    args_schema: Type[BaseModel] = DataAssetAppendArgs
    account_id: str = ""

    def _run(self, table_name: str, rows: list[dict[str, Any]], schema=None, idempotency_key: str = "") -> dict[str, Any]:
        from app.http.module import injector
        service = injector.get(_data_asset_service_type())
        return service.append_rows(_AccountProxy(self.account_id), table_name, schema, rows, idempotency_key=idempotency_key)


class DataAssetQueryTool(BaseTool):
    name: str = "data_asset_query"
    description: str = "从当前用户数据表中读取结构化记录"
    args_schema: Type[BaseModel] = DataAssetQueryArgs
    account_id: str = ""

    def _run(self, table_name: str, filters: dict[str, Any] | None = None, limit: int = 50) -> dict[str, Any]:
        from app.http.module import injector
        service = injector.get(_data_asset_service_type())
        return service.query_rows_by_name(table_name, _AccountProxy(self.account_id), filters or {}, limit)


def _data_asset_service_type():
    from internal.service import DataAssetService
    return DataAssetService


@add_attribute("args_schema", DataAssetAppendArgs)
def data_asset_append(**kwargs) -> BaseTool:
    return DataAssetAppendTool(**kwargs)


@add_attribute("args_schema", DataAssetQueryArgs)
def data_asset_query(**kwargs) -> BaseTool:
    return DataAssetQueryTool(**kwargs)
