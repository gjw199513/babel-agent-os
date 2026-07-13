#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/13 12:20
@Author  : Open Source Contributors
@File    : slidespeak.py
"""
import os
import time
from typing import Any, ClassVar, Dict, Type

import requests
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class SlideSpeakGeneratorArgsSchema(BaseModel):
    """SlideSpeak幻灯片生成工具参数"""
    content: str = Field(..., description="幻灯片内容，详细描述幻灯片的结构和内容")
    theme: str = Field(default="simple", description="幻灯片主题风格，如简约、商务、学术等")
    num_slides: int = Field(default=10, description="生成的幻灯片数量")


class SlideSpeakGeneratorTool(BaseTool):
    """SlideSpeak幻灯片生成工具"""

    name: str = "slidespeak"
    description: str = "使用SlideSpeak生成高质量的演示幻灯片，支持自定义内容和主题"
    args_schema: Type[BaseModel] = SlideSpeakGeneratorArgsSchema

    # SlideSpeak API URL
    API_URL: ClassVar[str] = "https://api.slidespeak.co/api/v1"

    def _run(self, *args: Any, **kwargs: Any) -> str:
        """执行幻灯片生成"""
        try:
            # 提取参数
            content = kwargs.get("content", "")
            theme = kwargs.get("theme", "simple")
            num_slides = kwargs.get("num_slides", 10)

            # 验证必要参数
            if not content:
                return "幻灯片内容不能为空，请提供详细的描述"

            # 获取API密钥
            api_key = os.getenv("SLIDESPEAK_API_KEY")
            if not api_key:
                return "未设置SlideSpeak API密钥，请设置SLIDESPEAK_API_KEY环境变量"

            # 构建请求头
            headers = {
                "Content-Type": "application/json",
                "X-API-Key": api_key
            }

            # 构建请求负载
            payload = {
                "plain_text": content,
                "theme": theme,
                "length": num_slides
            }

            # 发送生成请求
            response = requests.post(
                f"{self.API_URL}/presentation/generate",
                headers=headers,
                json=payload,
                timeout=30
            )

            # 处理响应
            if response.status_code != 200:
                return f"幻灯片生成请求失败: {response.text}"

            result = response.json()
            task_id = result.get("task_id")

            if not task_id:
                return "无法获取任务ID，生成失败"

            # 轮询任务状态
            download_url = self._wait_for_completion(task_id, headers)

            return f"幻灯片生成成功，下载地址: {download_url}"

        except requests.exceptions.RequestException as e:
            return f"请求SlideSpeak API时出错: {str(e)}"
        except Exception as e:
            return f"幻灯片生成过程中出错: {str(e)}"

    def _wait_for_completion(self, task_id: str, headers: Dict[str, str]) -> str:
        """等待任务完成并返回下载URL"""
        status_url = f"{self.API_URL}/task_status/{task_id}"

        # 最大尝试次数
        max_attempts = 30
        # 重试间隔（秒）
        retry_interval = 2

        for attempt in range(max_attempts):
            try:
                # 获取任务状态
                response = requests.get(status_url, headers=headers, timeout=10)

                if response.status_code != 200:
                    raise Exception(f"获取任务状态失败: HTTP {response.status_code}")

                status_data = response.json()
                task_status = status_data.get("task_status")

                if task_status == "SUCCESS":
                    task_result = status_data.get("task_result", {})
                    return task_result.get("url", "无法获取下载URL")

                if task_status in ["FAILURE", "REVOKED"]:
                    raise Exception(f"任务失败，状态: {task_status}")

                # 等待后重试
                time.sleep(retry_interval)

            except requests.exceptions.RequestException as e:
                raise Exception(f"请求状态API时出错: {str(e)}")

        raise Exception(f"等待任务完成超时，请稍后查看任务状态 (ID: {task_id})")

    async def _arun(self, *args: Any, **kwargs: Any) -> str:
        """异步执行幻灯片生成"""
        return self._run(*args, **kwargs)


@add_attribute("args_schema", SlideSpeakGeneratorArgsSchema)
def slidespeak_generator(**kwargs) -> BaseTool:
    """返回SlideSpeak幻灯片生成工具"""
    return SlideSpeakGeneratorTool()
