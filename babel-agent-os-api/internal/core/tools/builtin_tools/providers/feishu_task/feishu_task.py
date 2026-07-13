#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/12 11:30
@Author  : Open Source Contributors
@File    : feishu_task.py
"""
import json
from typing import Type, Any, Dict, List, Optional

import requests
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class FeishuTaskCreateArgsSchema(BaseModel):
    app_id: str = Field(description="飞书应用的App ID")
    app_secret: str = Field(description="飞书应用的App Secret")
    task_title: str = Field(description="任务标题")
    task_description: str = Field(default="", description="任务描述")
    due_date: Optional[str] = Field(default=None, description="任务截止日期，格式为YYYY-MM-DD")
    assignee_id: Optional[str] = Field(default=None, description="任务负责人的用户ID")


class FeishuTaskCreateTool(BaseTool):
    """飞书任务创建工具"""
    name: str = "feishu_task_create"
    description: str = "在飞书创建新任务"
    args_schema: Type[BaseModel] = FeishuTaskCreateArgsSchema

    def _run(self, *args: Any, **kwargs: Any) -> str:
        """创建飞书任务"""
        try:
            # 获取参数
            app_id = kwargs.get("app_id")
            app_secret = kwargs.get("app_secret")
            task_title = kwargs.get("task_title")
            task_description = kwargs.get("task_description", "")
            due_date = kwargs.get("due_date")
            assignee_id = kwargs.get("assignee_id")

            if not app_id or not app_secret:
                return "缺少飞书应用凭证信息"

            if not task_title:
                return "任务标题不能为空"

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

            # 创建任务
            task_url = "https://open.feishu.cn/open-apis/task/v1/tasks"
            task_headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {access_token}"
            }

            task_payload = {
                "summary": task_title,
                "description": task_description
            }

            # 添加可选参数
            if due_date:
                task_payload["due"] = {"date": due_date}

            if assignee_id:
                task_payload["assignees"] = [{"id": assignee_id}]

            task_response = requests.post(task_url, json=task_payload, headers=task_headers)
            task_response.raise_for_status()
            task_result = task_response.json()

            if task_result.get("code") != 0:
                return f"创建任务失败: {task_result.get('msg', '未知错误')}"

            # 返回任务信息
            task_id = task_result.get("data", {}).get("task", {}).get("id", "")
            return f"任务创建成功，任务ID: {task_id}"

        except Exception as e:
            return f"创建飞书任务失败: {str(e)}"


@add_attribute("args_schema", FeishuTaskCreateArgsSchema)
def feishu_task_create(**kwargs) -> BaseTool:
    """返回飞书任务创建工具"""
    return FeishuTaskCreateTool()
