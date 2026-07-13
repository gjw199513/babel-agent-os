#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/11 21:43
@Author  : Open Source Contributors
@File    : md_to_html.py
"""
import logging
import os
from typing import Optional

from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool, ToolException

from internal.lib.helper import add_attribute
from .utils import MDExporterStorage, LatexProcessor, BaseMDExporterTool


class MdToHtmlArgsSchema(BaseModel):
    md_text: str = Field(description="要转换为HTML的Markdown文本内容")
    enable_latex: bool = Field(default=True, description="是否启用LaTeX公式转换")


def _strip_markdown_wrapper(md_text: str) -> str:
    """去除Markdown文本中的代码块包装"""
    # 移除首尾空白
    md_text = md_text.strip()

    # 移除代码块包装（如果存在）
    wrapper = "```"
    if md_text.endswith(wrapper):
        if md_text.startswith(wrapper):
            md_text = md_text[len(wrapper): -len(wrapper)]
        elif md_text.startswith(f"{wrapper}markdown"):
            md_text = md_text[(len(f"{wrapper}markdown")): -len(wrapper)]

    return md_text


def _convert_markdown_to_html(md_text: str, enable_latex: bool = True) -> str:
    """将Markdown文本转换为HTML格式"""
    import markdown

    # 处理LaTeX公式（如果启用）
    if enable_latex:
        md_text = LatexProcessor.preprocess_latex_for_html(md_text)

    # 使用markdown库进行转换
    html = markdown.markdown(text=md_text, extensions=["extra", "toc"])

    # 为表格添加CSS样式
    css_for_table = """
    <!-- CSS for table -->
    <style>
        table, th, td {
            border: 1px solid;
        }
        table {
            width: 100%;
        }
    </style>
    """

    if "<table>" in html:
        return f"""
        {html}
        {css_for_table}
        """
    return html


@add_attribute("args_schema", MdToHtmlArgsSchema)
def md_to_html(**kwargs) -> BaseTool:
    """返回将Markdown文本转换为HTML的工具"""
    return MdToHtmlTool()


class MdToHtmlTool(BaseMDExporterTool):
    name: str = "md_to_html"
    description: str = "一个将Markdown文本转换为HTML的工具，支持LaTeX公式转换"
    args_schema: type[BaseModel] = MdToHtmlArgsSchema

    def _run(self, md_text: str, enable_latex: bool = True, **kwargs) -> str:
        try:
            # 验证输入
            self._handle_input_validation(md_text, "输入的Markdown文本为空")

            # 只有在工具被调用时才导入
            import markdown

            # 处理LaTeX公式（如果启用）
            if enable_latex:
                md_text = LatexProcessor.preprocess_latex_for_html(md_text)

            # 转换markdown为html
            html = markdown.markdown(text=md_text, extensions=["extra", "toc"])

            # 构建完整的HTML文档
            complete_html = f"""
            <!DOCTYPE html>
            <html>
            <head>
                <meta charset="UTF-8">
                <style>
                    body {{
                        font-family: Arial, sans-serif;
                        line-height: 1.6;
                        padding: 20px;
                        max-width: 800px;
                        margin: 0 auto;
                    }}
                    pre {{
                        background-color: #f5f5f5;
                        padding: 10px;
                        border-radius: 5px;
                        overflow-x: auto;
                    }}
                    code {{
                        background-color: #f5f5f5;
                        padding: 2px 4px;
                        border-radius: 3px;
                    }}
                    img {{
                        max-width: 100%;
                    }}
                    table, th, td {{
                        border: 1px solid;
                        padding: 8px;
                    }}
                    table {{
                        width: 100%;
                        border-collapse: collapse;
                        margin-bottom: 20px;
                    }}
                </style>
            </head>
            <body>
            {html}
            </body>
            </html>
            """

            # 使用基类方法处理输出，获取MinIO URL
            file_url = self._process_output(
                content=complete_html,
                file_name="document.html",
                content_type="text/html"
            )

            # 确保返回的是MinIO URL而非base64编码
            if not file_url.startswith(('http://', 'https://')):
                raise ToolException("无法生成MinIO URL，请检查MinIO服务配置")

            return file_url

        except Exception as e:
            raise ToolException(f"将Markdown转换为HTML失败: {str(e)}")
