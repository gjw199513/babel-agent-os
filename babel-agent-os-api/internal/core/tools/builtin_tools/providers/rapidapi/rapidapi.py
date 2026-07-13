#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/13 10:50
@Author  : Open Source Contributors
@File    : rapidapi.py
"""
import json
from typing import Type, Any, Dict, List, Optional, Union, Literal

import requests
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class RapidAPIRequestArgsSchema(BaseModel):
    api_name: str = Field(description="RapidAPI上的API名称")
    endpoint: str = Field(description="API端点路径")
    method: str = Field(
        default="GET",
        description="HTTP请求方法: GET, POST, PUT, DELETE等"
    )
    headers: Optional[Dict[str, str]] = Field(
        default=None,
        description="HTTP请求头，除了X-RapidAPI-Key和X-RapidAPI-Host之外的其他头部"
    )
    params: Optional[Dict[str, Any]] = Field(
        default=None,
        description="查询参数，用于GET请求"
    )
    body: Optional[Union[Dict[str, Any], str]] = Field(
        default=None,
        description="请求体，用于POST, PUT请求"
    )
    api_key: Optional[str] = Field(
        default=None,
        description="RapidAPI Key，如果不提供则使用环境变量中的值"
    )
    timeout: Optional[int] = Field(
        default=30,
        description="请求超时时间，单位为秒"
    )


class RapidAPIRequestTool(BaseTool):
    """RapidAPI请求工具"""
    name: str = "rapidapi_request"
    description: str = "向RapidAPI发送请求，支持各种API服务的调用"
    args_schema: Type[BaseModel] = RapidAPIRequestArgsSchema

    def _run(self, *args: Any, **kwargs: Any) -> str:
        """执行RapidAPI请求"""
        try:
            # 获取参数
            api_name = kwargs.get("api_name", "")
            endpoint = kwargs.get("endpoint", "")
            method = kwargs.get("method", "GET").upper()
            headers = kwargs.get("headers", {}) or {}
            params = kwargs.get("params", {}) or {}
            body_data = kwargs.get("body", {})
            api_key = kwargs.get("api_key", "")
            timeout = kwargs.get("timeout", 30)

            # 验证必要参数
            if not api_name:
                return "RapidAPI名称不能为空"

            if not endpoint:
                return "API端点不能为空"

            if method not in ["GET", "POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS"]:
                return f"不支持的HTTP方法: {method}"

            # 确保API密钥可用
            if not api_key:
                import os
                api_key = os.environ.get("RAPIDAPI_KEY", "")
                if not api_key:
                    return "未提供RapidAPI密钥，请通过api_key参数提供或设置RAPIDAPI_KEY环境变量"

            # 设置请求头
            full_headers = {
                "X-RapidAPI-Key": api_key,
                "X-RapidAPI-Host": f"{api_name}.p.rapidapi.com"
            }

            # 合并用户提供的头部
            if headers:
                full_headers.update(headers)

            # 准备请求主体数据
            if isinstance(body_data, dict) and body_data:
                if "Content-Type" not in full_headers:
                    full_headers["Content-Type"] = "application/json"
                body = json.dumps(body_data)
            else:
                body = body_data

            # 执行请求
            url = f"https://{api_name}.p.rapidapi.com{endpoint}"

            response = self._make_request(
                method=method,
                url=url,
                headers=full_headers,
                params=params,
                body=body,
                timeout=timeout
            )

            return response

        except Exception as e:
            return f"执行RapidAPI请求时出错: {str(e)}"

    def _make_request(
        self,
        method: str,
        url: str,
        headers: Dict[str, str],
        params: Dict[str, Any],
        body: Any,
        timeout: int
    ) -> str:
        """执行HTTP请求"""
        try:
            if method == "GET":
                response = requests.get(
                    url=url,
                    headers=headers,
                    params=params,
                    timeout=timeout
                )
            elif method == "POST":
                response = requests.post(
                    url=url,
                    headers=headers,
                    params=params,
                    data=body if isinstance(body, str) else None,
                    json=body if isinstance(body, dict) else None,
                    timeout=timeout
                )
            elif method == "PUT":
                response = requests.put(
                    url=url,
                    headers=headers,
                    params=params,
                    data=body if isinstance(body, str) else None,
                    json=body if isinstance(body, dict) else None,
                    timeout=timeout
                )
            elif method == "DELETE":
                response = requests.delete(
                    url=url,
                    headers=headers,
                    params=params,
                    data=body if isinstance(body, str) else None,
                    json=body if isinstance(body, dict) else None,
                    timeout=timeout
                )
            elif method == "PATCH":
                response = requests.patch(
                    url=url,
                    headers=headers,
                    params=params,
                    data=body if isinstance(body, str) else None,
                    json=body if isinstance(body, dict) else None,
                    timeout=timeout
                )
            elif method == "HEAD":
                response = requests.head(
                    url=url,
                    headers=headers,
                    params=params,
                    timeout=timeout
                )
            elif method == "OPTIONS":
                response = requests.options(
                    url=url,
                    headers=headers,
                    params=params,
                    timeout=timeout
                )
            else:
                return f"不支持的HTTP方法: {method}"

            # 处理响应
            status_code = response.status_code
            response_headers = dict(response.headers)

            # 尝试解析JSON响应
            try:
                response_body = response.json()
                response_text = json.dumps(response_body, indent=2, ensure_ascii=False)
            except:
                response_text = response.text

            # 格式化响应信息
            result = [
                f"状态码: {status_code}",
                f"响应头: {json.dumps(response_headers, indent=2, ensure_ascii=False)}",
                f"响应体:\n{response_text}"
            ]

            return "\n\n".join(result)

        except requests.exceptions.Timeout:
            return f"请求超时，超过{timeout}秒没有响应"

        except requests.exceptions.ConnectionError:
            return "连接错误，无法连接到RapidAPI服务器"

        except Exception as e:
            return f"请求执行时发生错误: {str(e)}"


@add_attribute("args_schema", RapidAPIRequestArgsSchema)
def rapidapi_request(**kwargs) -> BaseTool:
    """返回RapidAPI请求工具"""
    return RapidAPIRequestTool()
