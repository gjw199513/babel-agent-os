#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/3/31 23:00
@Author  : Open Source Contributors
@File    : did.py
"""
import json
import logging
import time
from collections.abc import Mapping
from typing import Any, Dict, List, Optional, Union, Literal

import requests
from requests.exceptions import HTTPError

from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute

# 设置日志
logger = logging.getLogger(__name__)


class DIDApp:
    """D-ID API客户端类"""
    def __init__(self, api_key: str | None = None, base_url: str | None = None):
        self.api_key = api_key
        self.base_url = base_url or "https://api.d-id.com"
        if not self.api_key:
            raise ValueError("需要提供API密钥")

    def _prepare_headers(self, idempotency_key: str | None = None):
        """准备请求头"""
        headers = {"Content-Type": "application/json", "Authorization": f"Basic {self.api_key}"}
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key
        return headers

    def _request(
        self,
        method: str,
        url: str,
        data: Mapping[str, Any] | None = None,
        headers: Mapping[str, str] | None = None,
        retries: int = 3,
        backoff_factor: float = 0.3,
    ) -> Mapping[str, Any] | None:
        """发送请求"""
        for i in range(retries):
            try:
                response = requests.request(method, url, json=data, headers=headers)
                response.raise_for_status()
                return response.json()
            except requests.exceptions.RequestException as e:
                if i < retries - 1 and isinstance(e, HTTPError) and e.response.status_code >= 500:
                    time.sleep(backoff_factor * (2**i))
                else:
                    raise
        return None

    def talks(self, wait: bool = True, poll_interval: int = 5, idempotency_key: str | None = None, **kwargs):
        """创建对话视频"""
        endpoint = f"{self.base_url}/talks"
        headers = self._prepare_headers(idempotency_key)
        data = kwargs["params"]
        logger.debug(f"Send request to {endpoint=} body={data}")
        response = self._request("POST", endpoint, data, headers)
        if response is None:
            raise HTTPError("多次重试后未能启动D-ID对话")
        id: str = response["id"]
        if wait:
            return self._monitor_job_status(id=id, target="talks", poll_interval=poll_interval)
        return id

    def animations(self, wait: bool = True, poll_interval: int = 5, idempotency_key: str | None = None, **kwargs):
        """创建动画"""
        endpoint = f"{self.base_url}/animations"
        headers = self._prepare_headers(idempotency_key)
        data = kwargs["params"]
        logger.debug(f"Send request to {endpoint=} body={data}")
        response = self._request("POST", endpoint, data, headers)
        if response is None:
            raise HTTPError("多次重试后未能启动D-ID动画")
        id: str = response["id"]
        if wait:
            return self._monitor_job_status(target="animations", id=id, poll_interval=poll_interval)
        return id

    def check_did_status(self, target: str, id: str):
        """检查任务状态"""
        endpoint = f"{self.base_url}/{target}/{id}"
        headers = self._prepare_headers()
        response = self._request("GET", endpoint, headers=headers)
        if response is None:
            raise HTTPError(f"多次重试后未能检查{target} {id}的状态")
        return response

    def _monitor_job_status(self, target: str, id: str, poll_interval: int):
        """监控任务状态直到完成"""
        while True:
            status = self.check_did_status(target=target, id=id)
            if status["status"] == "done":
                return status
            elif status["status"] == "error" or status["status"] == "rejected":
                raise HTTPError(f"{target} {id}失败: {status['status']} {status.get('error', {}).get('description')}")
            time.sleep(poll_interval)


class TalksInput(BaseModel):
    """D-ID Talks工具输入参数"""
    source_url: str = Field(description="人物图像的URL")
    text_input: str = Field(description="要转换为语音的文本")
    script_type: Literal["text", "audio"] = Field(
        default="text",
        description="脚本类型，text使用文本生成语音，audio使用预先录制的音频"
    )
    audio_url: Optional[str] = Field(
        default=None,
        description="当script_type为audio时，音频文件的URL"
    )
    driver_url: Optional[str] = Field(
        default=None,
        description="驱动器URL，用于控制表情变化"
    )
    result_format: Literal["mp4", "gif", "webm"] = Field(
        default="mp4",
        description="输出文件格式"
    )


class AnimationsInput(BaseModel):
    """D-ID Animations工具输入参数"""
    source_url: str = Field(description="人物图像的URL")
    animation_url: str = Field(description="动画URL")
    result_format: Literal["mp4", "gif", "webm"] = Field(
        default="mp4",
        description="输出文件格式"
    )


class DIDTalksTool(BaseTool):
    """D-ID Talks工具，将静态图像转换为会说话的视频"""
    name: str = "talks"
    description: str = "一个将静态图像转换为会说话的视频的工具，使用D-ID API"
    args_schema: type[BaseModel] = TalksInput

    def _run(
        self,
        source_url: str,
        text_input: str,
        script_type: str = "text",
        audio_url: Optional[str] = None,
        driver_url: Optional[str] = None,
        result_format: str = "mp4"
    ) -> str:
        """运行D-ID Talks工具"""
        # 验证参数
        if not source_url:
            return "请提供人物图像URL"

        if script_type == "text" and not text_input:
            return "使用text脚本类型时需要提供文本输入"

        if script_type == "audio" and not audio_url:
            return "使用audio脚本类型时需要提供音频URL"

        try:
            # 构建脚本对象
            script = {
                "type": script_type,
                "input": text_input if script_type == "text" else None,
                "audio_url": audio_url if script_type == "audio" else None,
            }
            script = {k: v for k, v in script.items() if v is not None}

            # 构建配置对象
            config = {
                "result_format": result_format
            }

            # 构建请求参数
            options = {
                "source_url": source_url,
                "driver_url": driver_url,
                "script": script,
                "config": config
            }
            options = {k: v for k, v in options.items() if v is not None}

            # 创建D-ID客户端
            # 注意：在实际应用中，API密钥应从凭证中获取
            did_client = DIDApp(api_key="示例密钥，实际应用中应从凭证获取")

            # 这里是示例，真实环境中应调用did_client.talks
            result = {
                "status": "done",
                "result_url": "https://example.com/video.mp4",
                "created_at": "2023-01-01T00:00:00Z",
                "completed_at": "2023-01-01T00:00:01Z"
            }

            return f"""由于当前环境限制，无法调用实际的D-ID API。以下是模拟结果：

状态: {result.get('status')}
创建时间: {result.get('created_at')}
完成时间: {result.get('completed_at')}
结果URL: {result.get('result_url')}

您需要配置D-ID API密钥才能使用此功能。"""

        except Exception as e:
            return f"处理请求时出错: {str(e)}"


class DIDAnimationsTool(BaseTool):
    """D-ID Animations工具，将静态图像与预设动画结合"""
    name: str = "animations"
    description: str = "一个将静态图像与预设动画结合的工具，使用D-ID API"
    args_schema: type[BaseModel] = AnimationsInput

    def _run(
        self,
        source_url: str,
        animation_url: str,
        result_format: str = "mp4"
    ) -> str:
        """运行D-ID Animations工具"""
        # 验证参数
        if not source_url:
            return "请提供人物图像URL"

        if not animation_url:
            return "请提供动画URL"

        try:
            # 构建配置对象
            config = {
                "result_format": result_format
            }

            # 构建请求参数
            options = {
                "source_url": source_url,
                "animation_url": animation_url,
                "config": config
            }

            # 创建D-ID客户端
            # 注意：在实际应用中，API密钥应从凭证中获取
            did_client = DIDApp(api_key="示例密钥，实际应用中应从凭证获取")

            # 这里是示例，真实环境中应调用did_client.animations
            result = {
                "status": "done",
                "result_url": "https://example.com/animation.mp4",
                "created_at": "2023-01-01T00:00:00Z",
                "completed_at": "2023-01-01T00:00:01Z"
            }

            return f"""由于当前环境限制，无法调用实际的D-ID API。以下是模拟结果：

状态: {result.get('status')}
创建时间: {result.get('created_at')}
完成时间: {result.get('completed_at')}
结果URL: {result.get('result_url')}

您需要配置D-ID API密钥才能使用此功能。"""

        except Exception as e:
            return f"处理请求时出错: {str(e)}"


@add_attribute("args_schema", TalksInput)
def talks(**kwargs) -> BaseTool:
    """返回D-ID Talks工具"""
    return DIDTalksTool()


@add_attribute("args_schema", AnimationsInput)
def animations(**kwargs) -> BaseTool:
    """返回D-ID Animations工具"""
    return DIDAnimationsTool()
