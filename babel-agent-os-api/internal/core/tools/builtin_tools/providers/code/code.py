#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/3/31 13:00
@Author  : Open Source Contributors
@File    : code.py
"""
import io
import sys
import traceback
from enum import Enum
from typing import Any, Dict, List, Optional, Union

from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class CodeLanguage(str, Enum):
    """代码语言枚举"""
    PYTHON3 = "python3"
    JAVASCRIPT = "javascript"


class SimpleCodeInput(BaseModel):
    """代码执行工具输入参数"""
    code: str = Field(description="要执行的代码")
    language: CodeLanguage = Field(
        default=CodeLanguage.PYTHON3,
        description="代码语言，支持python3和javascript"
    )


class CodeExecutionTool(BaseTool):
    """代码执行工具"""
    name: str = "execute_code"
    description: str = "一个执行简单代码的工具，支持Python和JavaScript"
    args_schema: type[BaseModel] = SimpleCodeInput

    def _run(self, code: str, language: CodeLanguage = CodeLanguage.PYTHON3) -> str:
        """运行代码执行工具"""
        if not code:
            return "请提供要执行的代码"

        # 检查语言是否支持
        if language not in {CodeLanguage.PYTHON3, CodeLanguage.JAVASCRIPT}:
            return f"目前只支持Python3和JavaScript，不支持{language}"

        # 执行代码
        result = self._execute_code(language, code)
        return result

    def _execute_code(self, language: CodeLanguage, code: str) -> str:
        """执行代码并返回结果"""
        if language == CodeLanguage.PYTHON3:
            return self._execute_python(code)
        elif language == CodeLanguage.JAVASCRIPT:
            return self._execute_javascript(code)
        else:
            return f"不支持的语言: {language}"

    def _execute_python(self, code: str) -> str:
        """执行Python代码"""
        # 捕获标准输出
        old_stdout = sys.stdout
        redirected_output = io.StringIO()
        sys.stdout = redirected_output

        # 执行代码并捕获异常
        result = ""
        try:
            # 使用locals()来存储局部变量，这样可以在代码中定义和使用变量
            local_vars = {}
            exec(code, {}, local_vars)

            # 获取标准输出
            output = redirected_output.getvalue()

            # 如果有返回值，添加到结果中
            if "_result" in local_vars:
                result = f"结果: {local_vars['_result']}\n"

            # 添加输出到结果
            if output:
                result += f"输出:\n{output}"

            # 如果结果为空，返回成功消息
            if not result:
                result = "代码执行成功，无输出"

        except Exception as e:
            # 获取异常信息
            error_msg = traceback.format_exc()
            result = f"执行错误:\n{error_msg}"

        finally:
            # 恢复标准输出
            sys.stdout = old_stdout

        return result

    def _execute_javascript(self, code: str) -> str:
        """执行JavaScript代码"""
        try:
            # 这里是示例实现，实际中可能需要使用Node.js或其他JavaScript运行时
            # 可以使用subprocess调用外部命令
            return "JavaScript执行功能尚未实现，请使用Python3"
        except Exception as e:
            return f"JavaScript执行错误: {str(e)}"


@add_attribute("args_schema", SimpleCodeInput)
def execute_code(**kwargs) -> BaseTool:
    """返回代码执行工具"""
    return CodeExecutionTool()
