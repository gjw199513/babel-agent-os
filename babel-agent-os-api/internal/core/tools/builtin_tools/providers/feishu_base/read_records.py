#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/26 10:35
@Author  : Open Source Contributors
@File    : read_records.py
"""
from typing import Any, Dict, Optional

from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.core.tools.utils.feish import FeishuAPI
from internal.lib.helper import add_attribute


class FeishuReadRecordsArgsSchema(BaseModel):
    app_token: str = Field(description="多维表格的token")
    table_id: str = Field(description="数据表ID")
    table_name: Optional[str] = Field(description="数据表名称，与table_id二选一，优先使用table_id", default="")
    record_ids: str = Field(description="要读取的记录ID列表，JSON数组字符串格式")
    user_id_type: Optional[str] = Field(description="用户ID类型", default="open_id")


@add_attribute("args_schema", FeishuReadRecordsArgsSchema)
def read_records(**kwargs) -> BaseTool:
    """返回使用batch_get API根据记录ID批量获取记录的LangChain工具"""

    class FeishuReadRecordsTool(BaseTool):
        """使用飞书batch_get API根据记录ID批量获取记录的工具"""
        name: str = "read_records"
        description: str = "根据记录ID列表，使用飞书batch_get API批量获取多条记录"
        args_schema: type[BaseModel] = FeishuReadRecordsArgsSchema

        def _run(self, app_token: str, table_id: str, table_name: str = "",
                record_ids: str = "", user_id_type: str = "open_id") -> Dict[str, Any]:
            """运行工具根据记录ID批量获取多条记录"""
            app_id = kwargs.get("app_id")
            app_secret = kwargs.get("app_secret")
            if not app_id or not app_secret:
                return {"error": "未配置飞书API凭据，请设置app_id和app_secret参数"}

            try:
                client = FeishuAPI(app_id, app_secret)
                result = client.read_records(app_token, table_id, table_name, record_ids, user_id_type)
                return result
            except Exception as e:
                return {"error": f"批量读取记录失败: {str(e)}"}

    return FeishuReadRecordsTool()
