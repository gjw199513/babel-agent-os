#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/11 21:43
@Author  : Open Source Contributors
@File    : md_to_docx.py
"""
import io
import re
import os
import tempfile
import base64
from pathlib import Path

from pydantic import BaseModel, Field
from langchain_core.tools import ToolException

from internal.lib.helper import add_attribute
from .utils import BaseMDExporterTool, LatexProcessor


class MdToDocxArgsSchema(BaseModel):
    md_text: str = Field(description="要转换为DOCX文件的Markdown文本内容")
    enable_latex: bool = Field(default=True, description="是否启用LaTeX公式转换")
    latex_as_image: bool = Field(default=True, description="是否将LaTeX公式转换为图片而非Word公式")


@add_attribute("args_schema", MdToDocxArgsSchema)
def md_to_docx(**kwargs) -> BaseMDExporterTool:
    """返回将Markdown文本转换为DOCX文件的工具"""
    return MdToDocxTool()


class MdToDocxTool(BaseMDExporterTool):
    name: str = "md_to_docx"
    description: str = "一个将Markdown文本转换为DOCX文件的工具，支持LaTeX公式转换，输出MinIO URL链接"
    args_schema: type[BaseModel] = MdToDocxArgsSchema

    def _run(self, md_text: str, enable_latex: bool = True, latex_as_image: bool = True, **kwargs) -> str:
        try:
            # 验证输入
            self._handle_input_validation(md_text, "输入的Markdown文本为空")

            # 这里需要导入一些库，只有当工具被调用时才会导入这些依赖
            import markdown
            from docx import Document
            from htmldocx import HtmlToDocx

            # 创建初始文档
            doc = Document()

            # 处理LaTeX公式
            equation_placeholders = []
            if enable_latex and latex_as_image:
                # 使用LatexProcessor将LaTeX公式转换为图片
                md_text, equation_placeholders = LatexProcessor.process_latex_to_images(md_text)

            # 将Markdown转换为HTML
            # 如果没有检测到LaTeX公式或者禁用了LaTeX处理，直接转换
            if not equation_placeholders:
                html = markdown.markdown(text=md_text, extensions=["extra", "toc"])

                # 使用htmldocx将HTML添加到文档
                parser = HtmlToDocx()
                parser.add_html_to_document(html, doc)
            else:
                # 如果有LaTeX公式，需要特殊处理
                # 先处理不包含占位符的部分
                md_without_placeholders = md_text
                for placeholder, _ in equation_placeholders:
                    # 将占位符替换为空格，以便后续处理
                    md_without_placeholders = md_without_placeholders.replace(placeholder, " ")

                # 将剩余的Markdown转换为HTML
                html = markdown.markdown(text=md_without_placeholders, extensions=["extra", "toc"])

                # 使用htmldocx将HTML添加到文档
                parser = HtmlToDocx()
                parser.add_html_to_document(html, doc)

                # 在适当的位置插入公式图片
                for placeholder, img_path in equation_placeholders:
                    for paragraph in doc.paragraphs:
                        if placeholder in paragraph.text:
                            # 获取图片索引的位置
                            start = paragraph.text.find(placeholder)
                            # 替换占位符为空格
                            paragraph.text = paragraph.text.replace(placeholder, " ")

                            # 在适当位置插入图片
                            run = paragraph.add_run()
                            run.add_picture(img_path, width=None, height=None)  # 自动调整大小
                            break

            # 设置中文字体
            if self._is_contains_chinese_chars(md_text):
                self._set_chinese_fonts(doc)

            # 保存为字节流
            result_bytes_io = io.BytesIO()
            doc.save(result_bytes_io)
            result_bytes_io.seek(0)

            # 使用基类方法处理输出，获取MinIO URL
            file_url = self._process_output(
                content=result_bytes_io.getvalue(),
                file_name="document.docx",
                content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            )

            # 确保返回的是MinIO URL而非base64编码
            if not file_url.startswith(('http://', 'https://')):
                raise ToolException("无法生成MinIO URL，请检查MinIO服务配置")

            return file_url

        except Exception as e:
            raise ToolException(f"将Markdown转换为DOCX文件失败: {str(e)}")

    def _is_contains_chinese_chars(self, text: str) -> bool:
        return bool(re.search(r'[\u4e00-\u9fff]', text))

    def _set_chinese_fonts(self, doc):
        from docx.oxml.ns import qn

        # 设置全局字体
        style = doc.styles['Normal']
        font = style.font
        font.name = 'Times New Roman'
        rPr = style.element.get_or_add_rPr()
        rPr.rFonts.set(qn('w:eastAsia'), '宋体')

    def _process_latex_to_images(self, md_text: str, doc) -> str:
        """
        处理Markdown中的LaTeX公式，将它们转换为图片并插入文档

        Args:
            md_text: Markdown文本
            doc: Word文档对象

        Returns:
            处理后的Markdown文本，其中LaTeX公式被替换为占位符
        """
        try:
            # 尝试导入matplotlib用于渲染LaTeX公式
            import matplotlib
            matplotlib.use('Agg')  # 使用非交互式后端
            import matplotlib.pyplot as plt
            from matplotlib import rcParams

            # 配置matplotlib适合渲染LaTeX公式
            rcParams['text.usetex'] = True
            rcParams['text.latex.preamble'] = r'\usepackage{amsmath,amssymb,amsfonts}'

            # 寻找所有行内公式 $...$
            inline_pattern = r'\$([^\$]+)\$'
            block_pattern = r'\$\$([^\$]+)\$\$'

            # 用于存储所有公式图片的文件路径和占位符
            equation_placeholders = []

            # 处理行内公式
            inline_matches = list(re.finditer(inline_pattern, md_text))
            for i, match in enumerate(inline_matches):
                formula = match.group(1)
                placeholder = f"[INLINE_EQUATION_{i}]"

                # 生成公式图片
                img_path = self._latex_to_image(formula, inline=True)

                if img_path:
                    equation_placeholders.append((placeholder, img_path))
                    # 替换原文本中的公式为占位符
                    md_text = md_text.replace(match.group(0), placeholder, 1)

            # 处理行间公式
            block_matches = list(re.finditer(block_pattern, md_text))
            for i, match in enumerate(block_matches):
                formula = match.group(1)
                placeholder = f"[BLOCK_EQUATION_{i}]"

                # 生成公式图片
                img_path = self._latex_to_image(formula, inline=False)

                if img_path:
                    equation_placeholders.append((placeholder, img_path))
                    # 替换原文本中的公式为占位符
                    md_text = md_text.replace(match.group(0), placeholder, 1)

            # 将公式图片插入到文档中
            # 先处理Markdown转HTML部分
            md_without_placeholders = md_text
            for placeholder, _ in equation_placeholders:
                # 将占位符替换为空格，以便后续处理
                md_without_placeholders = md_without_placeholders.replace(placeholder, " ")

            # 将剩余的Markdown转换为HTML
            html = markdown.markdown(text=md_without_placeholders, extensions=["extra", "toc"])

            # 使用htmldocx将HTML添加到文档
            parser = HtmlToDocx()
            parser.add_html_to_document(html, doc)

            # 在适当的位置插入公式图片
            for placeholder, img_path in equation_placeholders:
                for paragraph in doc.paragraphs:
                    if placeholder in paragraph.text:
                        # 获取图片索引的位置
                        start = paragraph.text.find(placeholder)
                        # 替换占位符为空格
                        paragraph.text = paragraph.text.replace(placeholder, " ")

                        # 在适当位置插入图片
                        run = paragraph.add_run()
                        run.add_picture(img_path, width=None, height=None)  # 自动调整大小
                        break

            # 返回一个空字符串，因为文档已经直接处理好了
            return ""

        except ImportError as e:
            # 如果无法导入matplotlib，回退到原始处理方式
            print(f"无法使用matplotlib渲染LaTeX公式: {e}")
            return md_text
        except Exception as e:
            # 其他错误，记录并回退
            print(f"处理LaTeX公式时出错: {e}")
            return md_text

    def _latex_to_image(self, formula: str, inline: bool = True) -> str:
        """
        将LaTeX公式转换为图片

        Args:
            formula: LaTeX公式
            inline: 是否是行内公式

        Returns:
            图片的临时文件路径，失败则返回None
        """
        try:
            import matplotlib.pyplot as plt
            from matplotlib import rcParams

            # 创建图形对象
            plt.figure(figsize=(10, 1) if inline else (10, 2))
            plt.axis('off')

            # 设置背景透明
            plt.gca().set_frame_on(False)

            # 渲染公式
            if inline:
                plt.text(0.5, 0.5, f"${formula}$",
                         fontsize=14, ha='center', va='center')
            else:
                plt.text(0.5, 0.5, f"$${formula}$$",
                         fontsize=16, ha='center', va='center')

            # 创建临时文件
            with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tmp:
                temp_path = tmp.name

            # 保存图像
            plt.savefig(temp_path, format='png', dpi=200,
                        bbox_inches='tight', pad_inches=0.1, transparent=True)
            plt.close()

            return temp_path

        except Exception as e:
            print(f"生成LaTeX公式图片失败: {e}")
            return None

    def _preprocess_latex(self, md_text: str) -> str:
        """
        预处理Markdown文本中的LaTeX公式

        Args:
            md_text: 原始Markdown文本

        Returns:
            处理后的Markdown文本，其中LaTeX公式被替换为特殊标记
        """
        # 替换行内公式 $...$
        inline_pattern = r'\$([^\$]+)\$'
        md_text = re.sub(inline_pattern, r'<span class="latex-equation" data-type="inline" data-formula="\1">$\1$</span>', md_text)

        # 替换行间公式 $$...$$
        block_pattern = r'\$\$([^\$]+)\$\$'
        md_text = re.sub(block_pattern, r'<div class="latex-equation" data-type="block" data-formula="\1">$$\1$$</div>', md_text)

        return md_text

    def _process_latex_equations(self, doc):
        """
        处理Word文档中的LaTeX公式，将其转换为Word公式格式

        Args:
            doc: Word文档对象
        """
        # 注意：这个方法在当前实现中不再使用，
        # 我们使用_process_latex_to_images替代，因为它更可靠
        pass
