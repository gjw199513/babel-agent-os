#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/3/31 18:20
@Author  : Open Source Contributors
@File    : comfyui.py
"""
import json
import random
import uuid
from enum import Enum
from typing import Any, Dict, List, Optional, Union, Literal

import base64
import io
from uuid import uuid4

from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class ModelType(str, Enum):
    """模型类型枚举"""
    SD15 = "SD15"
    SDXL = "SDXL"
    SD3 = "SD3"
    FLUX = "FLUX"


class Txt2ImgInput(BaseModel):
    """文本到图像工具输入参数"""
    prompt: str = Field(description="图像生成提示词，请尽可能详细地用英文描述您想要生成的图像")
    model: str = Field(description="模型名称")
    model_type: ModelType = Field(default=ModelType.SD15, description="模型类型")
    negative_prompt: str = Field(
        default="bad art, ugly, deformed, watermark, duplicated, discontinuous lines",
        description="负面提示词，用于指定不希望出现在图像中的元素"
    )
    width: int = Field(default=1024, description="图像宽度")
    height: int = Field(default=1024, description="图像高度")
    steps: int = Field(default=20, description="生成步数")
    cfg: float = Field(default=7.0, description="提示词相关性系数")
    sampler_name: str = Field(default="euler", description="采样方法")
    scheduler: str = Field(default="normal", description="调度器")
    lora_1: Optional[str] = Field(default=None, description="Lora模型1名称")
    lora_strength_1: Optional[float] = Field(default=1.0, description="Lora模型1权重")
    lora_2: Optional[str] = Field(default=None, description="Lora模型2名称")
    lora_strength_2: Optional[float] = Field(default=1.0, description="Lora模型2权重")
    lora_3: Optional[str] = Field(default=None, description="Lora模型3名称")
    lora_strength_3: Optional[float] = Field(default=1.0, description="Lora模型3权重")


class WorkflowInput(BaseModel):
    """工作流工具输入参数"""
    workflow_json: str = Field(description="ComfyUI工作流JSON")
    positive_prompt: str = Field(description="正面提示词")
    negative_prompt: str = Field(default="", description="负面提示词")
    image_ids: Optional[str] = Field(default=None, description="图像节点ID列表，以逗号分隔")
    seed_id: Optional[str] = Field(default=None, description="种子节点ID")


class ComfyUITxt2ImgTool(BaseTool):
    """ComfyUI文本到图像工具"""
    name: str = "txt2img"
    description: str = "一个使用ComfyUI将文本转换为图像的工具，支持SD1.5、SDXL、SD3和FLUX模型"
    args_schema: type[BaseModel] = Txt2ImgInput

    def _run(
        self,
        prompt: str,
        model: str,
        model_type: ModelType = ModelType.SD15,
        negative_prompt: str = "bad art, ugly, deformed, watermark, duplicated, discontinuous lines",
        width: int = 1024,
        height: int = 1024,
        steps: int = 20,
        cfg: float = 7.0,
        sampler_name: str = "euler",
        scheduler: str = "normal",
        lora_1: Optional[str] = None,
        lora_strength_1: Optional[float] = 1.0,
        lora_2: Optional[str] = None,
        lora_strength_2: Optional[float] = 1.0,
        lora_3: Optional[str] = None,
        lora_strength_3: Optional[float] = 1.0
    ) -> str:
        """运行Txt2Img工具"""
        # 验证参数
        if not prompt:
            return "请提供图像生成提示词"

        if not model:
            return "请提供模型名称"

        # 收集Lora列表
        lora_list = []
        lora_strength_list = []
        if lora_1:
            lora_list.append(lora_1)
            lora_strength_list.append(lora_strength_1)
        if lora_2:
            lora_list.append(lora_2)
            lora_strength_list.append(lora_strength_2)
        if lora_3:
            lora_list.append(lora_3)
            lora_strength_list.append(lora_strength_3)

        # 这里应该调用实际的ComfyUI API
        # 由于没有实际的API访问，返回一个模拟结果

        return f"""由于当前环境限制，无法调用实际的ComfyUI API。如需使用，请配置以下参数：

提示词: {prompt}
模型: {model}
模型类型: {model_type.value}
负面提示词: {negative_prompt}
尺寸: {width}x{height}
步数: {steps}
CFG值: {cfg}
采样方法: {sampler_name}
调度器: {scheduler}
Lora模型: {', '.join(lora_list) if lora_list else '无'}
Lora权重: {', '.join([str(s) for s in lora_strength_list]) if lora_strength_list else '无'}

您需要配置ComfyUI服务器才能使用此功能。"""


class ComfyUIWorkflowTool(BaseTool):
    """ComfyUI工作流工具"""
    name: str = "workflow"
    description: str = "一个执行自定义ComfyUI工作流的工具"
    args_schema: type[BaseModel] = WorkflowInput

    def _run(
        self,
        workflow_json: str,
        positive_prompt: str,
        negative_prompt: str = "",
        image_ids: Optional[str] = None,
        seed_id: Optional[str] = None
    ) -> str:
        """运行工作流工具"""
        # 验证参数
        if not workflow_json:
            return "请提供工作流JSON"

        if not positive_prompt:
            return "请提供正面提示词"

        # 尝试解析JSON
        try:
            json.loads(workflow_json)
        except json.JSONDecodeError:
            return "工作流JSON格式不正确"

        # 处理图像节点ID
        image_id_list = []
        if image_ids:
            image_id_list = image_ids.split(",")

        # 这里应该调用实际的ComfyUI API
        # 由于没有实际的API访问，返回一个模拟结果

        return f"""由于当前环境限制，无法调用实际的ComfyUI API。如需使用，请配置以下参数：

工作流JSON长度: {len(workflow_json)}字符
正面提示词: {positive_prompt}
负面提示词: {negative_prompt}
图像节点ID: {', '.join(image_id_list) if image_id_list else '无'}
种子节点ID: {seed_id if seed_id else '无'}

您需要配置ComfyUI服务器才能使用此功能。"""


@add_attribute("args_schema", Txt2ImgInput)
def txt2img(**kwargs) -> BaseTool:
    """返回Txt2Img工具"""
    return ComfyUITxt2ImgTool()


@add_attribute("args_schema", WorkflowInput)
def workflow(**kwargs) -> BaseTool:
    """返回工作流工具"""
    return ComfyUIWorkflowTool()
