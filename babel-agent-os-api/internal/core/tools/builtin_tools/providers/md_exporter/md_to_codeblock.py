#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/11 21:43
@Author  : Open Source Contributors
@File    : md_to_codeblock.py
"""
import re
import os
import tempfile
import base64
from typing import ClassVar, Dict, List

from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool, ToolException

from internal.lib.helper import add_attribute


class MdToCodeblockArgsSchema(BaseModel):
    md_text: str = Field(description="包含代码块的Markdown文本")


@add_attribute("args_schema", MdToCodeblockArgsSchema)
def md_to_codeblock(**kwargs) -> BaseTool:
    """返回将Markdown代码块提取为单独文件的工具"""
    return MdToCodeblockTool()


class MdToCodeblockTool(BaseTool):
    name: str = "md_to_codeblock"
    description: str = "一个提取Markdown中代码块的工具，将代码块内容提取并返回"
    args_schema: type[BaseModel] = MdToCodeblockArgsSchema

    # 语言到文件扩展名的映射
    LANG_TO_EXT: ClassVar[dict[str, str]] = {
        'python': '.py',
        'py': '.py',
        'javascript': '.js',
        'js': '.js',
        'typescript': '.ts',
        'ts': '.ts',
        'html': '.html',
        'css': '.css',
        'java': '.java',
        'c': '.c',
        'cpp': '.cpp',
        'c++': '.cpp',
        'csharp': '.cs',
        'cs': '.cs',
        'go': '.go',
        'rust': '.rs',
        'php': '.php',
        'ruby': '.rb',
        'bash': '.sh',
        'shell': '.sh',
        'sql': '.sql',
        'json': '.json',
        'xml': '.xml',
        'yaml': '.yaml',
        'yml': '.yml',
        'markdown': '.md',
        'md': '.md',
        'tex': '.tex',
        'r': '.r',
        'swift': '.swift',
        'kotlin': '.kt',
        'dart': '.dart',
        'scala': '.scala',
        'perl': '.pl',
        'lua': '.lua',
        'haskell': '.hs',
        'hs': '.hs',
    }

    def _run(self, md_text: str, **kwargs) -> str:
        try:
            if not md_text:
                raise ValueError("输入的Markdown文本为空")

            # 提取代码块
            code_blocks = self._extract_code_blocks(md_text)

            if not code_blocks:
                raise ValueError("未在Markdown文本中找到代码块")

            # 将代码块保存为文件
            result = self._save_code_blocks(code_blocks)

            return result

        except Exception as e:
            raise ToolException(f"提取代码块失败: {str(e)}")

    def _extract_code_blocks(self, md_text: str) -> List[Dict[str, str]]:
        """从Markdown文本中提取所有代码块"""
        # 匹配```language 开头，``` 结尾的代码块
        pattern = r'```(\w*)\s*\n(.*?)```'
        matches = re.finditer(pattern, md_text, re.DOTALL)

        code_blocks = []
        for i, match in enumerate(matches):
            language = match.group(1).strip().lower() or 'txt'  # 默认为txt
            code = match.group(2)

            # 确定文件扩展名
            extension = self.LANG_TO_EXT.get(language, '.txt')

            # 创建文件名 (根据语言和索引)
            filename = f"code_{i+1}{extension}"

            code_blocks.append({
                'language': language,
                'code': code,
                'filename': filename
            })

        return code_blocks

    def _save_code_blocks(self, code_blocks: List[Dict[str, str]]) -> str:
        """保存代码块到临时文件并返回结果信息"""
        # 创建临时目录
        with tempfile.TemporaryDirectory() as temp_dir:
            result_files = []
            for block in code_blocks:
                # 创建文件路径
                file_path = os.path.join(temp_dir, block['filename'])

                # 写入代码
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(block['code'])

                # 添加到结果
                result_files.append({
                    'filename': block['filename'],
                    'language': block['language'],
                    'path': file_path,
                    'content': block['code']
                })

            # 创建结果报告
            total_blocks = len(code_blocks)
            report = f"已提取{total_blocks}个代码块:\n\n"

            for i, file_info in enumerate(result_files):
                report += f"{i+1}. {file_info['filename']} ({file_info['language']})\n"
                report += f"内容预览:\n```{file_info['language']}\n"

                # 仅显示前10行作为预览
                preview_lines = file_info['content'].split('\n')[:10]
                report += '\n'.join(preview_lines)

                # 如果代码超过10行，显示省略标记
                if len(file_info['content'].split('\n')) > 10:
                    report += "\n... (省略剩余行)"

                report += "\n```\n\n"

            return report
