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


class StackExchangeSearchArgsSchema(BaseModel):
    """StackExchange问题搜索工具参数"""
    query: str = Field(..., description="搜索关键词或问题标题")
    site: str = Field(default="stackoverflow", description="StackExchange网站，如stackoverflow, superuser等")
    sort: str = Field(default="relevance", description="排序方式: relevance, activity, votes, creation")
    order: str = Field(default="desc", description="排序顺序: desc, asc")
    pagesize: int = Field(default=5, description="返回结果数量")
    accepted: bool = Field(default=False, description="是否只返回已采纳答案的问题")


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


class StackExchangeSearchTool(StackExchangeBaseTool):
    """StackExchange问题搜索工具"""

    name: str = "stackexchange_search"
    description: str = "在StackExchange网络（如Stack Overflow）上搜索问题"
    args_schema: type[BaseModel] = StackExchangeSearchArgsSchema

    def _run(self, *args: Any, **kwargs: Any) -> Dict:
        """执行StackExchange问题搜索"""
        try:
            # 提取参数
            query = kwargs.get("query", "")
            site = kwargs.get("site", "stackoverflow")
            sort = kwargs.get("sort", "relevance")
            order = kwargs.get("order", "desc")
            pagesize = kwargs.get("pagesize", 5)
            accepted = kwargs.get("accepted", False)

            # 验证必要参数
            if not query:
                return {"error": "搜索关键词不能为空"}

            # 构建请求参数
            params = {
                "intitle": query,
                "site": site,
                "sort": sort,
                "order": order,
                "pagesize": pagesize,
                "filter": "withbody",
            }

            # 添加已采纳答案筛选
            if accepted:
                params["accepted"] = "True"

            # 发送请求
            results = self._make_request("search", params)

            # 处理响应
            if "error" in results:
                return results

            # 格式化结果
            formatted_results = []

            if "items" in results:
                for item in results["items"]:
                    formatted_results.append({
                        "title": item.get("title", ""),
                        "link": item.get("link", ""),
                        "score": item.get("score", 0),
                        "answer_count": item.get("answer_count", 0),
                        "is_answered": item.get("is_answered", False),
                        "creation_date": item.get("creation_date", 0),
                        "question_id": item.get("question_id", ""),
                        "body": item.get("body", ""),
                        "tags": item.get("tags", []),
                    })

            return {"result": formatted_results, "has_more": results.get("has_more", False)}
        except Exception as e:
            return {"error": f"StackExchange搜索过程中出错: {str(e)}"}

    async def _arun(self, *args: Any, **kwargs: Any) -> Dict:
        """异步执行StackExchange问题搜索"""
        return self._run(*args, **kwargs)


@add_attribute("args_schema", StackExchangeSearchArgsSchema)
def stackexchange_search(**kwargs) -> BaseTool:
    """返回StackExchange问题搜索工具"""
    return StackExchangeSearchTool()
