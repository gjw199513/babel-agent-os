#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/26 10:15
@Author  : Open Source Contributors
@File    : get_base_info.py
"""
from typing import Any, Dict

from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.core.tools.utils.feish import FeishuAPI
from internal.lib.helper import add_attribute


class FeishuGetBaseInfoArgsSchema(BaseModel):
    app_token: str = Field(description="多维表格的token")


@add_attribute("args_schema", FeishuGetBaseInfoArgsSchema)
def get_base_info(**kwargs) -> BaseTool:
    """返回获取多维表格元数据的LangChain工具"""

    class FeishuGetBaseInfoTool(BaseTool):
        """获取多维表格元数据工具"""
        name: str = "get_base_info"
        description: str = "获取多维表格元数据"
        args_schema: type[BaseModel] = FeishuGetBaseInfoArgsSchema

        def _run(self, app_token: str) -> Dict[str, Any]:
            """运行工具获取多维表格元数据"""
            app_id = kwargs.get("app_id")
            app_secret = kwargs.get("app_secret")
            if not app_id or not app_secret:
                return {"error": "未配置飞书API凭据，请设置app_id和app_secret参数"}

            try:
                client = FeishuAPI(app_id, app_secret)
                result = client.get_base_info(app_token)
                return result
            except Exception as e:
                return {"error": f"获取多维表格元数据失败: {str(e)}"}

    return FeishuGetBaseInfoTool()
