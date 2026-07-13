#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/12 08:00
@Author  : CharlieWei
@File    : github_repositories.py
"""
import json
import os
from datetime import datetime
from typing import Any, Type
from urllib.parse import quote

import requests
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class GithubRepositoriesArgsSchema(BaseModel):
    query: str = Field(description="要搜索的查询条件，格式如'keywords+language:js'，language可以是其他开发语言")
    top_n: int = Field(default=5, description="从返回的结果中提取前N条记录")


class GithubRepositoriesTool(BaseTool):
    """搜索GitHub仓库，检索你需要的开源项目"""
    name: str = "github_repositories"
    description: str = "当你想搜索任何关键词的热门仓库或开源项目时可以使用此工具"
    args_schema: Type[BaseModel] = GithubRepositoriesArgsSchema

    def _run(self, *args: Any, **kwargs: Any) -> str:
        """根据传入的查询条件搜索GitHub仓库"""
        try:
            # 获取参数
            query = kwargs.get("query", "")
            top_n = kwargs.get("top_n", 5)

            # 检查参数
            if not query:
                return "请输入搜索关键字"

            # 获取API凭证
            github_api_key = os.getenv("GITHUB_API_KEY")
            if not github_api_key and 'GITHUB_API_KEY' in kwargs:
                github_api_key = kwargs.get('GITHUB_API_KEY')

            if not github_api_key:
                return "GitHub API Access Tokens is required."

            # 获取API版本
            api_version = kwargs.get("api_version", "2022-11-28")

            # 准备请求
            headers = {
                "Content-Type": "application/vnd.github+json",
                "Authorization": f"Bearer {github_api_key}",
                "X-GitHub-Api-Version": api_version,
            }

            # 创建会话
            s = requests.session()
            api_domain = "https://api.github.com"

            # 发送请求
            response = s.request(
                method="GET",
                headers=headers,
                url=f"{api_domain}/search/repositories?q={quote(query)}&sort=stars&per_page={top_n}&order=desc",
            )

            # 处理响应
            response_data = response.json()
            if response.status_code == 200 and isinstance(response_data.get("items"), list):
                contents = []
                if len(response_data.get("items")) > 0:
                    for item in response_data.get("items"):
                        content = {}
                        updated_at_object = datetime.strptime(item["updated_at"], "%Y-%m-%dT%H:%M:%SZ")
                        content["owner"] = item["owner"]["login"]
                        content["name"] = item["name"]
                        if item["description"] is not None:
                            content["description"] = (
                                item["description"][:100] + "..." if len(item["description"]) > 100 else item["description"]
                            )
                        else:
                            content["description"] = ""
                        content["url"] = item["html_url"]
                        content["star"] = item["watchers"]
                        content["forks"] = item["forks"]
                        content["updated"] = updated_at_object.strftime("%Y-%m-%d")
                        contents.append(content)
                    s.close()
                    return json.dumps(contents, ensure_ascii=False)
                else:
                    return f"No items related to {query} were found."
            else:
                return response.json().get("message")
        except Exception as e:
            return f"Error: {str(e)}"


@add_attribute("args_schema", GithubRepositoriesArgsSchema)
def github_repositories(**kwargs) -> BaseTool:
    """返回GitHub仓库搜索工具"""
    return GithubRepositoriesTool()
