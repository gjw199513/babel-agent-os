#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/12 13:30
@Author  : Open Source Contributors
@File    : feishu_calendar.py
"""
import json
from datetime import datetime
from typing import Type, Any, Dict, List, Optional

import requests
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class FeishuCalendarEventArgsSchema(BaseModel):
    app_id: str = Field(description="飞书应用的App ID")
    app_secret: str = Field(description="飞书应用的App Secret")
    calendar_id: Optional[str] = Field(default=None, description="日历ID，不填则使用主日历")
    title: str = Field(description="日程标题")
    start_time: str = Field(description="开始时间，格式为YYYY-MM-DDTHH:MM:SS+08:00")
    end_time: str = Field(description="结束时间，格式为YYYY-MM-DDTHH:MM:SS+08:00")
    description: Optional[str] = Field(default=None, description="日程描述")
    attendee_ids: Optional[List[str]] = Field(default=None, description="参与者用户ID列表")


class FeishuCalendarEventTool(BaseTool):
    """飞书日历事件创建工具"""
    name: str = "feishu_calendar_event"
    description: str = "创建飞书日历事件"
    args_schema: Type[BaseModel] = FeishuCalendarEventArgsSchema

    def _run(self, *args: Any, **kwargs: Any) -> str:
        """创建飞书日历事件"""
        try:
            # 获取参数
            app_id = kwargs.get("app_id")
            app_secret = kwargs.get("app_secret")
            calendar_id = kwargs.get("calendar_id")
            title = kwargs.get("title")
            start_time = kwargs.get("start_time")
            end_time = kwargs.get("end_time")
            description = kwargs.get("description", "")
            attendee_ids = kwargs.get("attendee_ids", [])

            if not app_id or not app_secret:
                return "缺少飞书应用凭证信息"

            if not title:
                return "日程标题不能为空"

            if not start_time or not end_time:
                return "开始时间和结束时间不能为空"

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

            # 如果未提供日历ID，获取主日历
            if not calendar_id:
                calendar_list_url = "https://open.feishu.cn/open-apis/calendar/v4/calendars"
                calendar_headers = {
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {access_token}"
                }

                calendar_response = requests.get(calendar_list_url, headers=calendar_headers)
                calendar_response.raise_for_status()
                calendar_result = calendar_response.json()

                if calendar_result.get("code") != 0:
                    return f"获取日历列表失败: {calendar_result.get('msg', '未知错误')}"

                calendars = calendar_result.get("data", {}).get("items", [])
                if not calendars:
                    return "未找到可用的日历"

                # 获取第一个日历作为主日历
                calendar_id = calendars[0].get("calendar_id", "")

            # 创建日历事件
            event_url = f"https://open.feishu.cn/open-apis/calendar/v4/calendars/{calendar_id}/events"
            event_headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {access_token}"
            }

            event_payload = {
                "summary": title,
                "start_time": {
                    "timestamp": start_time
                },
                "end_time": {
                    "timestamp": end_time
                }
            }

            if description:
                event_payload["description"] = description

            if attendee_ids:
                attendees = [{"user_id": user_id} for user_id in attendee_ids]
                event_payload["attendees"] = attendees

            event_response = requests.post(event_url, json=event_payload, headers=event_headers)
            event_response.raise_for_status()
            event_result = event_response.json()

            if event_result.get("code") != 0:
                return f"创建日历事件失败: {event_result.get('msg', '未知错误')}"

            # 返回事件信息
            event_id = event_result.get("data", {}).get("event", {}).get("event_id", "")
            event_url = event_result.get("data", {}).get("event", {}).get("url", "")

            result = f"日历事件创建成功！\n"
            result += f"标题: {title}\n"
            result += f"开始时间: {start_time}\n"
            result += f"结束时间: {end_time}\n"
            if event_url:
                result += f"链接: {event_url}\n"

            return result

        except Exception as e:
            return f"创建飞书日历事件失败: {str(e)}"


@add_attribute("args_schema", FeishuCalendarEventArgsSchema)
def feishu_calendar_event(**kwargs) -> BaseTool:
    """返回飞书日历事件创建工具"""
    return FeishuCalendarEventTool()
