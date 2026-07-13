#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/12 16:30
@Author  : Open Source Contributors
@File    : gitlab.py
"""
import json
from typing import Type, Any, Dict, List, Optional

import requests
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class GitlabSearchArgsSchema(BaseModel):
    query: str = Field(description="搜索关键词")
    scope: str = Field(default="projects", description="搜索范围：projects(项目)、issues(问题)、merge_requests(合并请求)、users(用户)")
    per_page: int = Field(default=5, description="每页结果数量，默认5条")
    gitlab_url: Optional[str] = Field(default=None, description="GitLab实例URL，例如：https://gitlab.com")


class GitlabSearchTool(BaseTool):
    """GitLab搜索工具"""
    name: str = "gitlab_search"
    description: str = "在GitLab上搜索项目、问题、合并请求或用户"
    args_schema: Type[BaseModel] = GitlabSearchArgsSchema

    def _run(self, *args: Any, **kwargs: Any) -> str:
        """执行GitLab搜索"""
        try:
            # 获取参数
            query = kwargs.get("query", "")
            scope = kwargs.get("scope", "projects")
            per_page = kwargs.get("per_page", 5)
            gitlab_url = kwargs.get("gitlab_url", "https://gitlab.com")

            if not query:
                return "搜索关键词不能为空"

            # 验证搜索范围有效性
            valid_scopes = ["projects", "issues", "merge_requests", "users"]
            if scope not in valid_scopes:
                return f"无效的搜索范围，请使用以下范围之一: {', '.join(valid_scopes)}"

            # 验证每页结果数量
            if per_page < 1 or per_page > 100:
                return "每页结果数量必须在1到100之间"

            # 获取GitLab访问令牌
            access_token = self.credentials.get("gitlab_token", "")

            if not access_token:
                return "缺少GitLab API凭证信息"

            # 规范化GitLab URL
            if gitlab_url.endswith("/"):
                gitlab_url = gitlab_url[:-1]

            # 构建API请求
            url = f"{gitlab_url}/api/v4/search"
            headers = {
                "Private-Token": access_token
            }

            # 构建查询参数
            params = {
                "search": query,
                "scope": scope,
                "per_page": per_page
            }

            # 发送请求
            response = requests.get(url, headers=headers, params=params)
            response.raise_for_status()
            results = response.json()

            if not results:
                return f"未找到与'{query}'相关的{scope}结果"

            # 根据不同的搜索范围构建结果文本
            search_results = f"GitLab {scope} 搜索结果 - '{query}':\n\n"

            if scope == "projects":
                for i, project in enumerate(results, 1):
                    name = project.get("name", "")
                    path_with_namespace = project.get("path_with_namespace", "")
                    description = project.get("description", "无描述")
                    web_url = project.get("web_url", "")

                    search_results += f"{i}. {name} ({path_with_namespace})\n"
                    search_results += f"   描述: {description}\n"
                    search_results += f"   链接: {web_url}\n\n"

            elif scope == "issues":
                for i, issue in enumerate(results, 1):
                    title = issue.get("title", "")
                    references = issue.get("references", {})
                    project_path = references.get("full", "")
                    web_url = issue.get("web_url", "")
                    state = issue.get("state", "")

                    search_results += f"{i}. {title}\n"
                    search_results += f"   项目: {project_path}\n"
                    search_results += f"   链接: {web_url}\n"
                    search_results += f"   状态: {state}\n\n"

            elif scope == "merge_requests":
                for i, mr in enumerate(results, 1):
                    title = mr.get("title", "")
                    references = mr.get("references", {})
                    project_path = references.get("full", "")
                    web_url = mr.get("web_url", "")
                    state = mr.get("state", "")

                    search_results += f"{i}. {title}\n"
                    search_results += f"   项目: {project_path}\n"
                    search_results += f"   链接: {web_url}\n"
                    search_results += f"   状态: {state}\n\n"

            elif scope == "users":
                for i, user in enumerate(results, 1):
                    username = user.get("username", "")
                    name = user.get("name", "")
                    web_url = user.get("web_url", "")

                    search_results += f"{i}. {name} (@{username})\n"
                    search_results += f"   链接: {web_url}\n\n"

            return search_results

        except Exception as e:
            return f"GitLab搜索失败: {str(e)}"


@add_attribute("args_schema", GitlabSearchArgsSchema)
def gitlab_search(**kwargs) -> BaseTool:
    """返回GitLab搜索工具"""
    return GitlabSearchTool()
