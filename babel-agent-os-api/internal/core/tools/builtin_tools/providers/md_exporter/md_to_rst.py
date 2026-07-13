#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/11 21:43
@Author  : Open Source Contributors
@File    : md_to_rst.py
"""
import re

from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool, ToolException

from internal.lib.helper import add_attribute


class MdToRstArgsSchema(BaseModel):
    md_text: str = Field(description="要转换为reStructuredText的Markdown文本")


@add_attribute("args_schema", MdToRstArgsSchema)
def md_to_rst(**kwargs) -> BaseTool:
    """返回将Markdown文本转换为reStructuredText的工具"""
    return MdToRstTool()


class MdToRstTool(BaseTool):
    name: str = "md_to_rst"
    description: str = "一个将Markdown文本转换为reStructuredText的工具"
    args_schema: type[BaseModel] = MdToRstArgsSchema

    def _run(self, md_text: str, **kwargs) -> str:
        try:
            # 只有在工具被调用时才导入
            import pypandoc

            if not md_text:
                raise ValueError("输入的Markdown文本为空")

            # 使用pypandoc将Markdown转换为reStructuredText
            rst_text = pypandoc.convert_text(md_text, 'rst', format='md')

            # 处理一些常见的格式问题
            rst_text = self._post_process_rst(rst_text)

            return rst_text

        except Exception as e:
            # 如果pypandoc不可用，尝试使用纯Python实现
            try:
                return self._manual_md_to_rst_conversion(md_text)
            except Exception as inner_error:
                raise ToolException(f"将Markdown转换为RST失败: {str(e)}; 后备转换也失败: {str(inner_error)}")

    def _post_process_rst(self, rst_text):
        """修复pypandoc转换后的一些常见问题"""
        # 确保标题下方有足够的下划线
        for line_num, line in enumerate(rst_text.split('\n')):
            if line_num > 0 and line and all(c == '=' for c in line):
                prev_line = rst_text.split('\n')[line_num-1]
                if len(line) < len(prev_line):
                    # 扩展下划线以匹配标题长度
                    rst_lines = rst_text.split('\n')
                    rst_lines[line_num] = '=' * len(prev_line)
                    rst_text = '\n'.join(rst_lines)

        # 修复代码块
        rst_text = re.sub(r'```([a-z]*)\n', r'::\n\n', rst_text)
        rst_text = re.sub(r'```\n', r'\n', rst_text)

        return rst_text

    def _manual_md_to_rst_conversion(self, md_text):
        """当pypandoc不可用时的基本转换实现"""
        # 初始化结果
        result = []

        # 按行处理
        lines = md_text.split('\n')
        i = 0
        while i < len(lines):
            line = lines[i]

            # 处理标题
            if line.startswith('#'):
                level = len(re.match(r'^#+', line).group(0))
                title = line.lstrip('#').strip()

                # RST标题样式
                underchar = '=' if level == 1 else '-' if level == 2 else '~' if level == 3 else '^' if level == 4 else '"'

                result.append(title)
                result.append(underchar * len(title))
                result.append('')

            # 处理无序列表
            elif line.strip().startswith('* ') or line.strip().startswith('- '):
                result.append('* ' + line.strip()[2:])

            # 处理有序列表
            elif re.match(r'^\d+\.', line.strip()):
                result.append('#. ' + re.sub(r'^\d+\.', '', line.strip()))

            # 处理代码块
            elif line.strip() == '```' or line.strip().startswith('```'):
                # 跳过开始标记
                i += 1
                result.append('::')
                result.append('')
                # 收集代码块内容
                while i < len(lines) and not lines[i].strip() == '```':
                    result.append('    ' + lines[i])
                    i += 1
                result.append('')

            # 处理行内代码
            elif '`' in line:
                # 处理行内代码
                line = re.sub(r'`([^`]+)`', r'``\1``', line)
                result.append(line)

            # 处理链接
            elif '[' in line and '](' in line:
                # Markdown格式: [text](url)
                # RST格式: `text <url>`_
                line = re.sub(r'\[([^\]]+)\]\(([^)]+)\)', r'`\1 <\2>`_', line)
                result.append(line)

            # 处理图片
            elif '!' in line:
                # Markdown格式: ![alt](url)
                # RST格式: .. image:: url
                match = re.search(r'!\[([^\]]*)\]\(([^)]+)\)', line)
                if match:
                    alt_text, url = match.groups()
                    result.append('.. image:: ' + url)
                    if alt_text:
                        result.append('   :alt: ' + alt_text)
                    result.append('')
                else:
                    result.append(line)

            # 处理水平线
            elif line.strip() == '---' or line.strip() == '***':
                result.append('-' * 80)
                result.append('')

            # 其他普通行
            else:
                result.append(line)

            i += 1

        return '\n'.join(result)
