#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/11 21:43
@Author  : Open Source Contributors
@File    : md_to_pdf.py
"""
import io

from pydantic import BaseModel, Field
from langchain_core.tools import ToolException

from internal.lib.helper import add_attribute
from .utils import BaseMDExporterTool, LatexProcessor


class MdToPdfArgsSchema(BaseModel):
    md_text: str = Field(description="要转换为PDF的Markdown文本内容")
    enable_latex: bool = Field(default=True, description="是否启用LaTeX公式转换")


@add_attribute("args_schema", MdToPdfArgsSchema)
def md_to_pdf(**kwargs) -> BaseMDExporterTool:
    """返回将Markdown文本转换为PDF的工具"""
    return MdToPdfTool()


class MdToPdfTool(BaseMDExporterTool):
    name: str = "md_to_pdf"
    description: str = "一个将Markdown文本转换为PDF的工具，支持LaTeX公式转换"
    args_schema: type[BaseModel] = MdToPdfArgsSchema

    def _run(self, md_text: str, enable_latex: bool = True, **kwargs) -> str:
        try:
            # 验证输入
            self._handle_input_validation(md_text, "输入的Markdown文本为空")

            # 只有在工具被调用时才导入
            import markdown
            from weasyprint import HTML

            # 处理LaTeX公式（如果启用）
            if enable_latex:
                md_text = LatexProcessor.preprocess_latex_for_html(md_text)

            # 创建一个完整的HTML文档
            html_content = markdown.markdown(text=md_text, extensions=["extra", "toc"])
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
            {html_content}
            </body>
            </html>
            """

            # 使用WeasyPrint将HTML转换为PDF
            pdf_bytes = io.BytesIO()
            # 注意：这里不要传递pdf_version和pdf_identifier参数，以兼容WeasyPrint 58.1
            # 变更前: HTML(string=complete_html).write_pdf(pdf_bytes)
            HTML(string=complete_html).write_pdf(target=pdf_bytes)
            pdf_bytes.seek(0)

            # 使用基类方法处理输出
            file_url = self._process_output(
                content=pdf_bytes.getvalue(),
                file_name="document.pdf",
                content_type="application/pdf"
            )

            # 确保返回的是MinIO URL而非base64编码
            if not file_url.startswith(('http://', 'https://')):
                raise ToolException("无法生成MinIO URL，请检查MinIO服务配置")

            return file_url

        except Exception as e:
            raise ToolException(f"将Markdown转换为PDF失败: {str(e)}")
