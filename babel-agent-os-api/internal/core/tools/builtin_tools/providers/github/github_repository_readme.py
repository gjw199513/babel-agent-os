#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/12 08:10
@Author  : itning
@File    : github_repository_readme.py
"""
import base64
import os
from typing import Any, Type

import requests
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class GithubRepositoryReadmeArgsSchema(BaseModel):
    owner: str = Field(description="仓库的账户所有者。名称不区分大小写。")
    repo: str = Field(description="仓库名称不带.git扩展名。名称不区分大小写。")
    ref: str = Field(default="", description="commit/branch/tag的名称。默认值：仓库的默认分支。")
    dir: str = Field(default="", description="查找README文件的备用路径。")


class GithubRepositoryReadmeTool(BaseTool):
    """从存储库某个目录中获取README"""
    name: str = "github_repository_readme"
    description: str = "当你想获取GitHub仓库中README文件内容时可以使用此工具"
    args_schema: Type[BaseModel] = GithubRepositoryReadmeArgsSchema

    def _run(self, *args: Any, **kwargs: Any) -> str:
        """获取指定仓库的README文件内容"""
        try:
            # 获取参数
            owner = kwargs.get("owner", "")
            repo = kwargs.get("repo", "")
            ref = kwargs.get("ref", "")
            dir_path = kwargs.get("dir", "")

            # 检查参数
            if not owner:
                return "请输入仓库拥有者"
            if not repo:
                return "请输入仓库名称"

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

            # 构建URL
            url = f"{api_domain}/repos/{owner}/{repo}/readme"
            if dir_path:
                url = f"{url}/{dir_path}"
            if ref:
                url = f"{url}?ref={ref}"

            # 发送请求
            response = s.request(
                method="GET",
                headers=headers,
                url=url,
            )

            # 处理响应
            response_data = response.json()
            if response.status_code == 200:
                if "base64" != response_data.get("encoding"):
                    return f"无法获取base64编码的readme，响应编码为 {response_data.get('encoding')}"

                content = response_data.get("content")
                if not content:
                    return "README内容为空"

                decoded_bytes = base64.b64decode(content)
                decoded_str = decoded_bytes.decode('utf-8')
                return decoded_str
            else:
                return f"请求失败: {response.status_code} {response_data.get('message')}"
        except Exception as e:
            return f"请求失败: {str(e)}"


@add_attribute("args_schema", GithubRepositoryReadmeArgsSchema)
def github_repository_readme(**kwargs) -> BaseTool:
    """返回GitHub仓库README内容获取工具"""
    return GithubRepositoryReadmeTool()
