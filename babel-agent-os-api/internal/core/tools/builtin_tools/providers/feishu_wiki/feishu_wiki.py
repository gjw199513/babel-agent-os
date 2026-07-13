#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/12 12:00
@Author  : Open Source Contributors
@File    : feishu_wiki.py
"""
import json
from typing import Type, Any, Dict, List, Optional

import requests
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class FeishuWikiSearchArgsSchema(BaseModel):
    app_id: str = Field(description="飞书应用的App ID")
    app_secret: str = Field(description="飞书应用的App Secret")
    space_id: str = Field(description="知识库空间ID")
    keyword: str = Field(description="搜索关键词")
    limit: int = Field(default=10, description="返回结果数量限制")


class FeishuWikiSearchTool(BaseTool):
    """飞书知识库搜索工具"""
    name: str = "feishu_wiki_search"
    description: str = "搜索飞书知识库内容"
    args_schema: Type[BaseModel] = FeishuWikiSearchArgsSchema

    def _run(self, *args: Any, **kwargs: Any) -> str:
        """搜索飞书知识库"""
        try:
            # 获取参数
            app_id = kwargs.get("app_id")
            app_secret = kwargs.get("app_secret")
            space_id = kwargs.get("space_id")
            keyword = kwargs.get("keyword")
            limit = kwargs.get("limit", 10)

            if not app_id or not app_secret:
                return "缺少飞书应用凭证信息"

            if not space_id:
                return "知识库空间ID不能为空"

            if not keyword:
                return "搜索关键词不能为空"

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

            # 搜索知识库
            search_url = f"https://open.feishu.cn/open-apis/wiki/v2/spaces/{space_id}/nodes/search"
            search_headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {access_token}"
            }

            search_payload = {
                "keyword": keyword,
                "page_size": limit
            }

            search_response = requests.post(search_url, json=search_payload, headers=search_headers)
            search_response.raise_for_status()
            search_result = search_response.json()

            if search_result.get("code") != 0:
                return f"搜索知识库失败: {search_result.get('msg', '未知错误')}"

            # 处理搜索结果
            nodes = search_result.get("data", {}).get("items", [])

            if not nodes:
                return f"未找到与'{keyword}'相关的知识库内容"

            # 构建结果文本
            result = f"在知识库中找到 {len(nodes)} 条与'{keyword}'相关的内容:\n\n"

            for i, node in enumerate(nodes, 1):
                title = node.get("title", "无标题")
                node_id = node.get("node_id", "")
                node_type = node.get("node_type", "")
                node_url = node.get("node_url", "")

                result += f"{i}. {title}\n"
                result += f"   类型: {node_type}\n"
                if node_url:
                    result += f"   链接: {node_url}\n"
                result += "\n"

            return result

        except Exception as e:
            return f"搜索飞书知识库失败: {str(e)}"


@add_attribute("args_schema", FeishuWikiSearchArgsSchema)
def feishu_wiki_search(**kwargs) -> BaseTool:
    """返回飞书知识库搜索工具"""
    return FeishuWikiSearchTool()
