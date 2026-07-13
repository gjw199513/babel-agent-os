#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/12 18:30
@Author  : Open Source Contributors
@File    : judge0ce.py
"""
import base64
import json
import time
from typing import Type, Any, Dict, List, Optional

import requests
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


# 支持的语言ID映射
LANGUAGE_MAP = {
    "c": 50,
    "cpp": 54,
    "java": 62,
    "python": 71,
    "ruby": 72,
    "go": 60,
    "rust": 73,
    "javascript": 63,
    "typescript": 74,
    "php": 68,
    "swift": 83,
    "csharp": 51,
    "kotlin": 78,
    "scala": 81,
    "bash": 46,
    "sql": 82,
    "perl": 67,
    "r": 80
}


class Judge0ceExecuteArgsSchema(BaseModel):
    code: str = Field(description="要执行的代码")
    language: str = Field(description="代码语言，例如：python、java、cpp等")
    stdin: Optional[str] = Field(default="", description="标准输入")
    timeout: int = Field(default=5, description="执行超时时间（秒）")


class Judge0ceExecuteTool(BaseTool):
    """Judge0 CE代码执行工具"""
    name: str = "judge0ce_execute"
    description: str = "使用Judge0 CE执行多种编程语言的代码"
    args_schema: Type[BaseModel] = Judge0ceExecuteArgsSchema

    def _run(self, *args: Any, **kwargs: Any) -> str:
        """执行代码"""
        try:
            # 获取参数
            code = kwargs.get("code", "")
            language = kwargs.get("language", "").lower()
            stdin = kwargs.get("stdin", "")
            timeout = kwargs.get("timeout", 5)

            if not code:
                return "代码不能为空"

            if not language:
                return "语言不能为空"

            # 获取语言ID
            language_id = LANGUAGE_MAP.get(language)
            if not language_id:
                return f"不支持的语言: {language}。支持的语言有: {', '.join(LANGUAGE_MAP.keys())}"

            # 验证超时时间
            if timeout < 1 or timeout > 15:
                return "超时时间必须在1-15秒之间"

            # 获取API密钥和URL
            api_key = self.credentials.get("judge0ce_key", "")
            base_url = self.credentials.get("judge0ce_url", "https://judge0-ce.p.rapidapi.com")

            # 构建API请求
            headers = {
                "Content-Type": "application/json",
                "X-RapidAPI-Key": api_key,
                "X-RapidAPI-Host": "judge0-ce.p.rapidapi.com"
            }

            # 创建提交
            submission_url = f"{base_url}/submissions"
            submission_payload = {
                "language_id": language_id,
                "source_code": base64.b64encode(code.encode()).decode(),
                "stdin": base64.b64encode(stdin.encode()).decode() if stdin else None,
                "expected_output": None,
                "cpu_time_limit": timeout,
                "wait": False
            }

            # 发送提交请求
            response = requests.post(submission_url, json=submission_payload, headers=headers)
            response.raise_for_status()
            submission = response.json()

            token = submission.get("token")
            if not token:
                return "提交失败，未获取到令牌"

            # 等待执行完成
            max_wait_time = timeout + 5  # 额外5秒等待时间
            wait_interval = 0.5
            elapsed_time = 0

            while elapsed_time < max_wait_time:
                # 获取执行结果
                result_url = f"{base_url}/submissions/{token}?base64_encoded=true"
                result_response = requests.get(result_url, headers=headers)
                result_response.raise_for_status()
                result = result_response.json()

                status_id = result.get("status", {}).get("id")

                # 判断执行是否完成
                if status_id in [1, 2]:  # 1: In Queue, 2: Processing
                    time.sleep(wait_interval)
                    elapsed_time += wait_interval
                    continue
                else:
                    break

            # 处理执行结果
            status = result.get("status", {})
            status_id = status.get("id")
            status_description = status.get("description", "未知状态")

            stdout = base64.b64decode(result.get("stdout", "")).decode("utf-8") if result.get("stdout") else ""
            stderr = base64.b64decode(result.get("stderr", "")).decode("utf-8") if result.get("stderr") else ""
            compile_output = base64.b64decode(result.get("compile_output", "")).decode("utf-8") if result.get("compile_output") else ""
            message = base64.b64decode(result.get("message", "")).decode("utf-8") if result.get("message") else ""
            time_used = result.get("time", "未知")
            memory_used = result.get("memory", "未知")

            # 构建结果文本
            execution_result = f"代码执行结果 ({language}):\n\n"
            execution_result += f"状态: {status_description}\n"

            if time_used != "未知":
                execution_result += f"执行时间: {time_used}秒\n"

            if memory_used != "未知":
                execution_result += f"内存使用: {memory_used} KB\n"

            execution_result += "\n"

            # 添加编译输出（如果有）
            if compile_output:
                execution_result += f"编译输出:\n{compile_output}\n\n"

            # 添加标准输出（如果有）
            if stdout:
                execution_result += f"标准输出:\n{stdout}\n\n"

            # 添加标准错误（如果有）
            if stderr:
                execution_result += f"标准错误:\n{stderr}\n\n"

            # 添加其他消息（如果有）
            if message:
                execution_result += f"消息:\n{message}\n\n"

            return execution_result

        except Exception as e:
            return f"Judge0 CE代码执行失败: {str(e)}"


@add_attribute("args_schema", Judge0ceExecuteArgsSchema)
def judge0ce_execute(**kwargs) -> BaseTool:
    """返回Judge0 CE代码执行工具"""
    return Judge0ceExecuteTool()
