#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/12 14:00
@Author  : Open Source Contributors
@File    : feishu_spreadsheet.py
"""
import json
from typing import Type, Any, Dict, List, Optional

import requests
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class FeishuSpreadsheetReadArgsSchema(BaseModel):
    app_id: str = Field(description="飞书应用的App ID")
    app_secret: str = Field(description="飞书应用的App Secret")
    spreadsheet_token: str = Field(description="电子表格的Token")
    sheet_id: str = Field(description="工作表ID")
    range: str = Field(description="范围，如：A1:D5或Sheet1!A1:D5")


class FeishuSpreadsheetReadTool(BaseTool):
    """飞书电子表格读取工具"""
    name: str = "feishu_spreadsheet_read"
    description: str = "读取飞书电子表格数据"
    args_schema: Type[BaseModel] = FeishuSpreadsheetReadArgsSchema

    def _run(self, *args: Any, **kwargs: Any) -> str:
        """读取飞书电子表格数据"""
        try:
            # 获取参数
            app_id = kwargs.get("app_id")
            app_secret = kwargs.get("app_secret")
            spreadsheet_token = kwargs.get("spreadsheet_token")
            sheet_id = kwargs.get("sheet_id")
            range_str = kwargs.get("range")

            if not app_id or not app_secret:
                return "缺少飞书应用凭证信息"

            if not spreadsheet_token:
                return "电子表格Token不能为空"

            if not sheet_id:
                return "工作表ID不能为空"

            if not range_str:
                return "范围不能为空"

            # 获取访问令牌
            token_url = "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal"
            token_payload = {
                "app_id": app_id,
                "app_secret": app_secret
            }
            token_headers = {"Content-Type": "application/json"}

            token_response = requests.post(token_url, json=token_payload, headers=token_headers)
            token_response.raise_for_status()
            token_result = token_response.json()

            if token_result.get("code") != 0:
                return f"获取访问令牌失败: {token_result.get('msg', '未知错误')}"

            access_token = token_result.get("tenant_access_token")

            # 读取电子表格数据
            sheet_url = f"https://open.feishu.cn/open-apis/sheets/v2/spreadsheets/{spreadsheet_token}/values/{sheet_id}!{range_str}"
            sheet_headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {access_token}"
            }

            sheet_response = requests.get(sheet_url, headers=sheet_headers)
            sheet_response.raise_for_status()
            sheet_result = sheet_response.json()

            if sheet_result.get("code") != 0:
                return f"读取电子表格数据失败: {sheet_result.get('msg', '未知错误')}"

            # 处理数据
            values = sheet_result.get("data", {}).get("valueRange", {}).get("values", [])

            if not values:
                return "未读取到数据"

            # 构建结果文本
            result = f"从电子表格读取到 {len(values)} 行数据:\n\n"

            # 构建表格形式的结果
            for row in values:
                result += " | ".join([str(cell) for cell in row]) + "\n"

            return result

        except Exception as e:
            return f"读取飞书电子表格失败: {str(e)}"


@add_attribute("args_schema", FeishuSpreadsheetReadArgsSchema)
def feishu_spreadsheet_read(**kwargs) -> BaseTool:
    """返回飞书电子表格读取工具"""
    return FeishuSpreadsheetReadTool()
