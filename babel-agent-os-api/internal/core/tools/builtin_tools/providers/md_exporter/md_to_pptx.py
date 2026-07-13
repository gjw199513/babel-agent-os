#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/11 21:43
@Author  : Open Source Contributors
@File    : md_to_pptx.py
"""
import io
import re

from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool, ToolException

from internal.lib.helper import add_attribute
from .utils import MDExporterStorage


class MdToPptxArgsSchema(BaseModel):
    md_text: str = Field(description="要转换为PPTX演示文稿的Markdown文本")


@add_attribute("args_schema", MdToPptxArgsSchema)
def md_to_pptx(**kwargs) -> BaseTool:
    """返回将Markdown文本转换为PPTX的工具"""
    return MdToPptxTool()


class MdToPptxTool(BaseTool):
    name: str = "md_to_pptx"
    description: str = "一个将Markdown文本转换为PPTX演示文稿的工具"
    args_schema: type[BaseModel] = MdToPptxArgsSchema

    def _run(self, md_text: str, **kwargs) -> str:
        try:
            # 只有在工具被调用时才导入依赖
            from pptx import Presentation
            from pptx.util import Inches, Pt
            from pptx.enum.text import PP_ALIGN
            import markdown

            if not md_text:
                raise ValueError("输入的Markdown文本为空")

            # 将Markdown分割成幻灯片
            slides_content = self._split_markdown_to_slides(md_text)

            # 创建演示文稿
            prs = Presentation()

            # 添加幻灯片
            for slide_content in slides_content:
                # 提取标题
                title = None
                title_match = re.search(r'^#+\s+(.+)$', slide_content, re.MULTILINE)
                if title_match:
                    title = title_match.group(1).strip()
                    # 从内容中移除标题
                    slide_content = re.sub(r'^#+\s+.+$', '', slide_content, count=1, flags=re.MULTILINE).strip()

                # 添加幻灯片
                slide_layout = prs.slide_layouts[1]  # 使用标题和内容的布局
                slide = prs.slides.add_slide(slide_layout)

                # 设置标题
                if title:
                    title_shape = slide.shapes.title
                    title_shape.text = title

                # 设置内容
                if slide_content:
                    content_shape = slide.placeholders[1]

                    # 将Markdown转换为HTML
                    html_content = markdown.markdown(slide_content)

                    # 从HTML提取文本（简单处理）
                    text_content = self._extract_text_from_html(html_content)

                    # 如果有列表，则添加列表形式
                    if '<ul>' in html_content or '<ol>' in html_content:
                        list_items = re.findall(r'<li>(.*?)</li>', html_content)
                        tf = content_shape.text_frame
                        tf.clear()

                        for item in list_items:
                            p = tf.add_paragraph()
                            p.text = self._extract_text_from_html(item)
                            p.level = 0
                    else:
                        content_shape.text = text_content

            # 将演示文稿保存到字节流
            pptx_bytes = io.BytesIO()
            prs.save(pptx_bytes)
            pptx_bytes.seek(0)

            # 获取存储服务实例
            storage = MDExporterStorage.get_instance()
            # 确保存储桶存在
            storage.ensure_bucket_exists()

            # 保存文件并获取URL
            file_url = storage.save_file_and_get_url(
                content=pptx_bytes.getvalue(),
                file_name="presentation.pptx",
                content_type="application/vnd.openxmlformats-officedocument.presentationml.presentation"
            )

            return file_url

        except Exception as e:
            raise ToolException(f"将Markdown转换为PPTX失败: {str(e)}")

    def _split_markdown_to_slides(self, md_text):
        """将Markdown文本分割为幻灯片"""
        # 使用一级标题或水平线作为幻灯片分隔符
        slide_pattern = r'(?:^#\s.+$|^-{3,}$|^\*{3,}$|^_{3,}$)'
        slide_matches = re.finditer(slide_pattern, md_text, re.MULTILINE)

        # 获取所有分隔点的位置
        split_points = [0]  # 从文档开始
        for match in slide_matches:
            split_points.append(match.start())

        if not split_points or split_points[0] != 0:
            split_points.insert(0, 0)

        # 处理边界情况
        if len(split_points) == 1:
            return [md_text]  # 整个文档只有一张幻灯片

        # 分割成幻灯片
        slides = []
        for i in range(len(split_points) - 1):
            slide_content = md_text[split_points[i]:split_points[i+1]].strip()
            if slide_content:
                slides.append(slide_content)

        # 添加最后一张幻灯片
        last_slide = md_text[split_points[-1]:].strip()
        if last_slide:
            slides.append(last_slide)

        return slides

    def _extract_text_from_html(self, html):
        """从HTML中提取纯文本内容"""
        # 移除HTML标签
        text = re.sub('<[^>]*>', '', html)

        # 处理特殊字符
        text = text.replace('&amp;', '&')
        text = text.replace('&lt;', '<')
        text = text.replace('&gt;', '>')
        text = text.replace('&quot;', '"')
        text = text.replace('&#39;', "'")

        return text
