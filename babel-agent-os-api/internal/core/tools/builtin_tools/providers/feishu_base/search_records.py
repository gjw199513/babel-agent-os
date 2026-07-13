#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/27 16:35
@Author  : Open Source Contributors
@File    : search_records.py
"""
import json
from typing import Any, Dict, Optional, Union, List

from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.core.tools.utils.feish import FeishuAPI
from internal.lib.helper import add_attribute


class FeishuSearchRecordsArgsSchema(BaseModel):
    app_token: str = Field(description="多维表格的token")
    table_id: str = Field(description="数据表ID")
    table_name: Optional[str] = Field(description="数据表名称，与table_id二选一，优先使用table_id", default="")
    view_id: Optional[str] = Field(description="视图ID", default="")
    field_names: Optional[str] = Field(description="要返回的字段名列表，JSON数组字符串格式", default="")
    sort: Optional[str] = Field(description="排序条件，JSON数组字符串格式", default="")
    filters: Optional[str] = Field(description="过滤条件，JSON对象字符串格式", default="")
    page_token: Optional[str] = Field(description="分页标记", default="")
    page_size: Optional[int] = Field(description="每页记录数", default=20)
    automatic_fields: Optional[bool] = Field(description="是否返回自动创建的字段", default=False)
    user_id_type: Optional[str] = Field(description="用户ID类型", default="open_id")


@add_attribute("args_schema", FeishuSearchRecordsArgsSchema)
def search_records(**kwargs) -> BaseTool:
    """返回使用飞书search接口查询记录的LangChain工具"""

    class FeishuSearchRecordsTool(BaseTool):
        """使用飞书search接口查询记录工具"""
        name: str = "search_records"
        description: str = "查询飞书多维表格中的记录，有筛选条件时使用search接口，无筛选条件时使用list接口"
        args_schema: type[BaseModel] = FeishuSearchRecordsArgsSchema

        def _run(self, app_token: str, table_id: str, table_name: str = "", view_id: str = "",
                 field_names: str = "", sort: str = "", filters: str = "",
                 page_token: str = "", page_size: int = 20, automatic_fields: bool = False,
                 user_id_type: str = "open_id") -> Dict[str, Any]:
            """运行工具使用飞书search接口查询记录"""
            app_id = kwargs.get("app_id")
            app_secret = kwargs.get("app_secret")
            if not app_id or not app_secret:
                return {"error": "未配置飞书API凭据，请设置app_id和app_secret参数"}

            try:
                client = FeishuAPI(app_id, app_secret)

                # 处理URL中的app_token和table_id
                if app_token and app_token.startswith("http"):
                    parsed_app_token, parsed_table_id = client.parse_base_url(app_token)
                    if parsed_app_token:
                        app_token = parsed_app_token
                    if not table_id and parsed_table_id:
                        table_id = parsed_table_id

                # 验证和解析JSON参数
                try:
                    if field_names and isinstance(field_names, str) and field_names.strip():
                        json.loads(field_names)

                    if sort and isinstance(sort, str) and sort.strip():
                        json.loads(sort)

                    if filters and isinstance(filters, str) and filters.strip():
                        json.loads(filters)
                except json.JSONDecodeError as je:
                    return {"error": f"参数格式错误，不是有效的JSON: {str(je)}"}

                # 调用API
                result = client.search_record(
                    app_token=app_token,
                    table_id=table_id,
                    table_name=table_name,
                    view_id=view_id,
                    field_names=field_names,
                    sort=sort,
                    filters=filters,
                    page_token=page_token,
                    page_size=page_size,
                    automatic_fields=automatic_fields,
                    user_id_type=user_id_type
                )

                return result
            except Exception as e:
                return {"error": f"查询记录失败: {str(e)}"}

    return FeishuSearchRecordsTool()
