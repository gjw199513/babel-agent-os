#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/13 10:30
@Author  : Open Source Contributors
@File    : qrcode.py
"""
import io
import tempfile
from typing import Type, Any, Dict, List, Optional, Union, Literal

from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class QRCodeGeneratorArgsSchema(BaseModel):
    content: str = Field(description="要编码为二维码的内容")
    error_correction: str = Field(
        default="M",
        description="纠错等级(L:7%,M:15%,Q:25%,H:30%)"
    )
    border: int = Field(default=4, description="二维码边框宽度，默认为4")
    box_size: int = Field(default=10, description="二维码中每个小方块的像素数量")
    fill_color: str = Field(default="black", description="二维码填充颜色")
    back_color: str = Field(default="white", description="二维码背景颜色")


class QRCodeGeneratorTool(BaseTool):
    """二维码生成工具"""
    name: str = "qrcode_generator"
    description: str = "生成二维码图片，支持自定义参数如纠错级别、尺寸等"
    args_schema: Type[BaseModel] = QRCodeGeneratorArgsSchema

    def _run(self, *args: Any, **kwargs: Any) -> str:
        """生成二维码图像"""
        try:
            # 获取参数
            content = kwargs.get("content", "").strip()
            error_correction = kwargs.get("error_correction", "M").upper()
            border = kwargs.get("border", 4)
            box_size = kwargs.get("box_size", 10)
            fill_color = kwargs.get("fill_color", "black")
            back_color = kwargs.get("back_color", "white")

            # 验证参数
            if not content:
                return "内容不能为空"

            # 模拟生成二维码
            return f"二维码生成成功，内容: {content}（实际二维码生成库未安装，这只是模拟响应）"

        except Exception as e:
            return f"生成二维码时出错: {str(e)}"


@add_attribute("args_schema", QRCodeGeneratorArgsSchema)
def qrcode_generator(**kwargs) -> BaseTool:
    """返回二维码生成工具"""
    return QRCodeGeneratorTool()
