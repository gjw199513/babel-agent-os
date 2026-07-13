#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/11 21:43
@Author  : Open Source Contributors
@File    : md_to_latex.py
"""
import re

from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool, ToolException

from internal.lib.helper import add_attribute
from .utils import BaseMDExporterTool


class MdToLatexArgsSchema(BaseModel):
    md_text: str = Field(description="要转换为LaTeX的Markdown文本")
    preserve_latex_formulas: bool = Field(default=True, description="是否保留原始LaTeX公式")


@add_attribute("args_schema", MdToLatexArgsSchema)
def md_to_latex(**kwargs) -> BaseTool:
    """返回将Markdown文本转换为LaTeX的工具"""
    return MdToLatexTool()


class MdToLatexTool(BaseMDExporterTool):
    name: str = "md_to_latex"
    description: str = "一个将Markdown文本转换为LaTeX的工具，保留原始LaTeX公式"
    args_schema: type[BaseModel] = MdToLatexArgsSchema

    def _run(self, md_text: str, preserve_latex_formulas: bool = True, **kwargs) -> str:
        try:
            # 验证输入
            self._handle_input_validation(md_text, "输入的Markdown文本为空")

            # 只有在工具被调用时才导入
            import markdown

            # 提取和保存LaTeX公式
            if preserve_latex_formulas:
                md_text, formulas = self._extract_latex_formulas(md_text)

            # 先将Markdown转换为HTML
            html = markdown.markdown(text=md_text, extensions=["extra", "toc"])

            # 将HTML转换为LaTeX
            latex = self._html_to_latex(html)

            # 恢复LaTeX公式
            if preserve_latex_formulas:
                latex = self._restore_latex_formulas(latex, formulas)

            # 创建完整的LaTeX文档
            complete_latex = self._create_complete_latex_document(latex)

            # 提取标题作为文件名
            title = "document"
            title_match = re.search(r'\\title{(.*?)}', complete_latex)
            if title_match:
                extracted_title = title_match.group(1)
                if extracted_title and extracted_title != "Markdown转LaTeX":
                    title = re.sub(r'[^\w\s-]', '', extracted_title).strip().replace(' ', '_')

            # 保存文件并获取URL
            file_url = self._process_output(
                content=complete_latex,
                file_name=f"{title}.tex",
                content_type="application/x-tex"
            )

            # 确保返回的是MinIO URL而非base64编码
            if not file_url.startswith(('http://', 'https://')):
                raise ToolException("无法生成MinIO URL，请检查MinIO服务配置")

            return file_url

        except Exception as e:
            raise ToolException(f"将Markdown转换为LaTeX失败: {str(e)}")

    def _extract_latex_formulas(self, md_text):
        """提取原始LaTeX公式并替换为占位符"""
        # 存储所有提取的公式和对应的占位符
        formulas = []

        # 处理行内公式 $...$
        inline_pattern = r'\$([^\$]+)\$'
        inline_matches = list(re.finditer(inline_pattern, md_text))
        for i, match in enumerate(inline_matches):
            formula = match.group(0)  # 包括$符号
            placeholder = f"INLINE_LATEX_FORMULA_{i}"
            formulas.append((placeholder, formula))
            md_text = md_text.replace(formula, placeholder, 1)

        # 处理行间公式 $$...$$
        block_pattern = r'\$\$([^\$]+)\$\$'
        block_matches = list(re.finditer(block_pattern, md_text))
        for i, match in enumerate(block_matches):
            formula = match.group(0)  # 包括$$符号
            placeholder = f"BLOCK_LATEX_FORMULA_{i}"
            formulas.append((placeholder, formula))
            md_text = md_text.replace(formula, placeholder, 1)

        return md_text, formulas

    def _restore_latex_formulas(self, latex_text, formulas):
        """恢复原始LaTeX公式"""
        for placeholder, formula in formulas:
            if "INLINE_LATEX_FORMULA_" in placeholder:
                # 对于行内公式，直接恢复原始公式
                latex_text = latex_text.replace(placeholder, formula)
            elif "BLOCK_LATEX_FORMULA_" in placeholder:
                # 对于行间公式，使用LaTeX的equation环境
                formula_content = formula[2:-2]  # 移除$$包装
                latex_formula = f"\\begin{{equation}}\n{formula_content}\n\\end{{equation}}"
                latex_text = latex_text.replace(placeholder, latex_formula)

        return latex_text

    def _html_to_latex(self, html_content):
        """将HTML转换为LaTeX"""
        # 处理标题
        latex = html_content

        # 处理标题标签
        for i in range(6, 0, -1):
            latex = re.sub(f'<h{i}>(.*?)</h{i}>', lambda m: f"\\{'sub' * (i-1)}section*{{{m.group(1)}}}\n\n", latex)

        # 处理段落
        latex = re.sub('<p>(.*?)</p>', lambda m: f"{m.group(1)}\n\n", latex)

        # 处理强调
        latex = re.sub('<strong>(.*?)</strong>', lambda m: f"\\textbf{{{m.group(1)}}}", latex)
        latex = re.sub('<em>(.*?)</em>', lambda m: f"\\textit{{{m.group(1)}}}", latex)

        # 处理代码块
        latex = re.sub('<pre><code>(.*?)</code></pre>', lambda m: f"\\begin{{verbatim}}\n{m.group(1)}\n\\end{{verbatim}}\n", latex, flags=re.DOTALL)

        # 处理行内代码
        latex = re.sub('<code>(.*?)</code>', lambda m: f"\\texttt{{{m.group(1)}}}", latex)

        # 处理列表
        latex = re.sub('<ul>(.*?)</ul>', lambda m: f"\\begin{{itemize}}\n{m.group(1)}\\end{{itemize}}\n", latex, flags=re.DOTALL)
        latex = re.sub('<ol>(.*?)</ol>', lambda m: f"\\begin{{enumerate}}\n{m.group(1)}\\end{{enumerate}}\n", latex, flags=re.DOTALL)
        latex = re.sub('<li>(.*?)</li>', lambda m: f"\\item {m.group(1)}\n", latex)

        # 处理链接
        latex = re.sub('<a href="(.*?)">(.*?)</a>', lambda m: f"\\href{{{m.group(1)}}}{{{m.group(2)}}}", latex)

        # 处理图片
        latex = re.sub('<img src="(.*?)" alt="(.*?)".*?>', lambda m: f"\\includegraphics{{{m.group(1)}}}\n\\caption{{{m.group(2)}}}", latex)

        # 处理表格
        if '<table>' in latex:
            latex = self._process_tables(latex)

        # 清理HTML标签
        latex = re.sub('<[^>]*>', '', latex)

        # 处理特殊字符
        special_chars = {
            '&amp;': '\\&',
            '&lt;': '<',
            '&gt;': '>',
            '&quot;': '"',
            '&#39;': "'",
            '%': '\\%',
            '$': '\\$',
            '{': '\\{',
            '}': '\\}',
            '_': '\\_',
            '#': '\\#',
            '~': '\\~{}',
            '^': '\\^{}',
            '\\': '\\textbackslash{}',
        }

        for char, replacement in special_chars.items():
            latex = latex.replace(char, replacement)

        return latex

    def _process_tables(self, html_content):
        """处理HTML表格转换为LaTeX表格"""
        # 提取表格
        table_pattern = r'<table>(.*?)</table>'
        tables = re.finditer(table_pattern, html_content, re.DOTALL)

        for table_match in tables:
            table_html = table_match.group(0)
            table_content = table_match.group(1)

            # 提取表头行
            header_pattern = r'<thead>(.*?)</thead>'
            header_match = re.search(header_pattern, table_content, re.DOTALL)

            if header_match:
                header_html = header_match.group(1)
                header_cells = re.findall(r'<th>(.*?)</th>', header_html, re.DOTALL)
                num_columns = len(header_cells)
            else:
                # 尝试从第一行获取列数
                first_row = re.search(r'<tr>(.*?)</tr>', table_content, re.DOTALL)
                if first_row:
                    header_cells = re.findall(r'<td>(.*?)</td>', first_row.group(1), re.DOTALL)
                    num_columns = len(header_cells)
                else:
                    num_columns = 3  # 默认列数

            # 创建LaTeX表格
            latex_table = f"\\begin{{tabular}}{{|{'c|' * num_columns}}}\n\\hline\n"

            # 添加表头
            if header_match:
                latex_table += " & ".join(header_cells) + " \\\\ \\hline\n"

            # 添加表格行
            rows = re.finditer(r'<tr>(.*?)</tr>', re.sub(r'<thead>.*?</thead>', '', table_content, flags=re.DOTALL), re.DOTALL)
            for row_match in rows:
                row_html = row_match.group(1)
                row_cells = re.findall(r'<td>(.*?)</td>', row_html, re.DOTALL)

                # 如果单元格数量少于列数，添加空单元格
                while len(row_cells) < num_columns:
                    row_cells.append('')

                latex_table += " & ".join(row_cells) + " \\\\ \\hline\n"

            latex_table += "\\end{tabular}\n"

            # 替换原HTML表格
            html_content = html_content.replace(table_html, latex_table)

        return html_content

    def _create_complete_latex_document(self, latex_content):
        """创建完整的LaTeX文档"""
        document = """\\documentclass{article}
\\usepackage[utf8]{inputenc}
\\usepackage{amsmath}
\\usepackage{amssymb}
\\usepackage{graphicx}
\\usepackage{hyperref}
\\usepackage{listings}
\\usepackage{xcolor}
\\usepackage{booktabs}
\\usepackage{tabularx}
\\usepackage{geometry}
\\geometry{a4paper, margin=1in}

\\title{Markdown转LaTeX}
\\author{}
\\date{\\today}

\\begin{document}

\\maketitle

"""
        document += latex_content
        document += "\n\\end{document}"

        return document
