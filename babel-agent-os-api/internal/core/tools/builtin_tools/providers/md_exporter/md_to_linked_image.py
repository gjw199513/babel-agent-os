#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/11 21:43
@Author  : Open Source Contributors
@File    : md_to_linked_image.py
"""
import re
import base64
import tempfile
import os
from urllib.parse import urlparse
from typing import List, Dict

from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool, ToolException

from internal.lib.helper import add_attribute


class MdToLinkedImageArgsSchema(BaseModel):
    md_text: str = Field(description="包含图片链接的Markdown文本")


@add_attribute("args_schema", MdToLinkedImageArgsSchema)
def md_to_linked_image(**kwargs) -> BaseTool:
    """返回从Markdown中提取图片链接的工具"""
    return MdToLinkedImageTool()


class MdToLinkedImageTool(BaseTool):
    name: str = "md_to_linked_image"
    description: str = "一个从Markdown文本中提取图片链接的工具"
    args_schema: type[BaseModel] = MdToLinkedImageArgsSchema

    def _run(self, md_text: str, **kwargs) -> str:
        try:
            # 只有在工具被调用时才导入
            import requests

            if not md_text:
                raise ValueError("输入的Markdown文本为空")

            # 提取图片链接
            image_links = self._extract_image_links(md_text)

            if not image_links:
                raise ValueError("未在Markdown文本中找到图片链接")

            # 创建结果报告
            result = self._create_report(image_links)

            return result

        except Exception as e:
            raise ToolException(f"提取图片链接失败: {str(e)}")

    def _extract_image_links(self, md_text: str) -> List[Dict[str, str]]:
        """从Markdown文本中提取所有图片链接"""
        # 匹配Markdown图片标记 ![alt](url)
        pattern = r'!\[(.*?)\]\((.*?)\)'
        matches = re.finditer(pattern, md_text)

        images = []
        for i, match in enumerate(matches):
            alt_text = match.group(1)
            image_url = match.group(2)

            # 清理URL (移除引号等)
            image_url = image_url.strip('"\'')

            # 确定图片类型
            image_type = self._get_image_type(image_url)

            # 生成文件名
            filename = f"image_{i+1}.{image_type}"

            images.append({
                'alt_text': alt_text,
                'url': image_url,
                'filename': filename,
                'type': image_type
            })

        return images

    def _get_image_type(self, url: str) -> str:
        """从URL确定图片类型"""
        # 检查URL中的文件扩展名
        parsed_url = urlparse(url)
        path = parsed_url.path

        # 提取扩展名
        if '.' in path:
            ext = path.split('.')[-1].lower()
            # 检查是否是有效的图片扩展名
            if ext in ['jpg', 'jpeg', 'png', 'gif', 'bmp', 'webp', 'svg']:
                return ext

        # 无法从URL确定类型，默认为'jpg'
        return 'jpg'

    def _create_report(self, images: List[Dict[str, str]]) -> str:
        """创建图片链接的报告"""
        total_images = len(images)
        report = f"已提取{total_images}个图片链接:\n\n"

        for i, image in enumerate(images):
            report += f"{i+1}. {image['filename']}\n"
            report += f"   链接: {image['url']}\n"
            if image['alt_text']:
                report += f"   描述: {image['alt_text']}\n"
            report += "\n"

            # 添加链接预览的Markdown
            report += f"![{image['alt_text']}]({image['url']})\n\n"

        return report
