#!/usr/bin/env python
# -*- coding: utf-8 -*-

import os
import json
from typing import Any, ClassVar, Dict, List, Optional, Union
from enum import Enum

import requests
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class SortType(str, Enum):
    RELEVANCE = "relevance"
    ACTIVITY = "activity"
    VOTES = "votes"
    CREATION = "creation"


class OrderType(str, Enum):
    ASC = "asc"
    DESC = "desc"


class StackExchangeAnswersArgsSchema(BaseModel):
    """StackExchange问题答案获取工具参数"""
    question_id: str = Field(..., description="问题ID")
    site: str = Field(default="stackoverflow", description="StackExchange网站，如stackoverflow, superuser等")
    sort: str = Field(default="votes", description="排序方式: votes, activity, creation")
    order: str = Field(default="desc", description="排序顺序: desc, asc")
    filter: str = Field(default="withbody", description="过滤器类型: withbody, default")


class StackExchangeBaseTool(BaseTool):
    """StackExchange基础工具类"""

    API_BASE_URL: ClassVar[str] = "https://api.stackexchange.com/2.3"

    def _get_api_key(self) -> str:
        """获取API密钥"""
        api_key = os.getenv("STACKEXCHANGE_API_KEY")
        if not api_key:
            raise ValueError("未设置StackExchange API密钥，请设置STACKEXCHANGE_API_KEY环境变量")
        return api_key

    def _make_request(self, endpoint: str, params: Dict[str, Any]) -> Dict:
        """发送API请求"""
        api_key = self._get_api_key()

        # 构建请求URL
        url = f"{self.API_BASE_URL}/{endpoint}"

        # 添加API密钥
        params["key"] = api_key

        # 发送请求
        try:
            response = requests.get(url, params=params, timeout=30)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            return {"error": f"请求StackExchange API时出错: {str(e)}"}
        except json.JSONDecodeError:
            return {"error": "无效的JSON响应"}


class StackExchangeAnswersTool(StackExchangeBaseTool):
    """StackExchange问题答案获取工具"""

    name: str = "stackexchange_answers"
    description: str = "获取StackExchange网络上特定问题的答案"
    args_schema: type[BaseModel] = StackExchangeAnswersArgsSchema

    def _run(self, *args: Any, **kwargs: Any) -> Dict:
        """获取StackExchange问题答案"""
        try:
            # 提取参数
            question_id = kwargs.get("question_id", "")
            site = kwargs.get("site", "stackoverflow")
            sort = kwargs.get("sort", "votes")
            order = kwargs.get("order", "desc")
            filter = kwargs.get("filter", "withbody")

            # 验证必要参数
            if not question_id:
                return {"error": "问题ID不能为空"}

            # 构建请求参数
            params = {
                "site": site,
                "sort": sort,
                "order": order,
                "filter": filter,
            }

            # 发送请求
            results = self._make_request(f"questions/{question_id}/answers", params)

            # 处理响应
            if "error" in results:
                return results

            # 格式化结果
            formatted_results = []

            if "items" in results:
                for item in results["items"]:
                    formatted_results.append({
                        "answer_id": item.get("answer_id", ""),
                        "is_accepted": item.get("is_accepted", False),
                        "score": item.get("score", 0),
                        "creation_date": item.get("creation_date", 0),
                        "body": item.get("body", ""),
                        "link": item.get("link", ""),
                        "owner": {
                            "display_name": item.get("owner", {}).get("display_name", ""),
                            "reputation": item.get("owner", {}).get("reputation", 0),
                        },
                    })

            return {"result": formatted_results, "has_more": results.get("has_more", False)}
        except Exception as e:
            return {"error": f"获取StackExchange答案过程中出错: {str(e)}"}

    async def _arun(self, *args: Any, **kwargs: Any) -> Dict:
        """异步获取StackExchange问题答案"""
        return self._run(*args, **kwargs)


@add_attribute("args_schema", StackExchangeAnswersArgsSchema)
def stackexchange_answers(**kwargs) -> BaseTool:
    """返回StackExchange问题答案获取工具"""
    return StackExchangeAnswersTool()
