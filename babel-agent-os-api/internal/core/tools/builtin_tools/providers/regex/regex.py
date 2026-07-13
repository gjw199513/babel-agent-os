#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/13 10:40
@Author  : Open Source Contributors
@File    : regex.py
"""
import re
from typing import Any, ClassVar, Dict, List, Literal, Optional, Type, Union

from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class RegexToolArgsSchema(BaseModel):
    pattern: str = Field(description="正则表达式模式")
    text: str = Field(description="要匹配的文本")
    operation: str = Field(
        default="match",
        description="操作类型: match(匹配), search(搜索), findall(查找所有), sub(替换)"
    )
    replacement: Optional[str] = Field(
        default=None,
        description="替换字符串, 仅在operation=sub时使用"
    )
    flags: Optional[str] = Field(
        default=None,
        description="正则表达式标志, 多个标志用|分隔, 如: i|m|s"
    )


class RegexTool(BaseTool):
    """正则表达式工具"""
    name: str = "regex_tool"
    description: str = "执行正则表达式操作，支持匹配、搜索、查找和替换功能"
    args_schema: Type[BaseModel] = RegexToolArgsSchema

    # 操作类型映射
    OPERATIONS: ClassVar[dict[str, str]] = {
        "match": re.match,
        "search": re.search,
        "findall": re.findall,
        "sub": re.sub,
    }

    # 标志映射
    FLAGS_MAPPING: ClassVar[dict[str, int]] = {
        "i": re.IGNORECASE,  # 忽略大小写
        "m": re.MULTILINE,   # 多行模式
        "s": re.DOTALL,      # 点号匹配所有字符包括换行符
        "x": re.VERBOSE,     # 详细模式
        "a": re.ASCII,       # ASCII模式
        "u": re.UNICODE,     # Unicode模式
    }

    def _run(self, *args: Any, **kwargs: Any) -> str:
        """执行正则表达式操作"""
        try:
            # 获取参数
            pattern = kwargs.get("pattern", "")
            text = kwargs.get("text", "")
            operation = kwargs.get("operation", "match").lower()
            replacement = kwargs.get("replacement", "")
            flags_str = kwargs.get("flags", "")

            # 验证参数
            if not pattern:
                return "正则表达式模式不能为空"

            if not text:
                return "要匹配的文本不能为空"

            if operation not in self.OPERATIONS:
                return f"无效的操作类型，必须是以下之一: {', '.join(self.OPERATIONS.keys())}"

            if operation == "sub" and replacement is None:
                return "替换操作需要提供replacement参数"

            # 解析标志
            flags = 0
            if flags_str:
                flag_list = flags_str.split('|')
                for flag in flag_list:
                    if flag in self.FLAGS_MAPPING:
                        flags |= self.FLAGS_MAPPING[flag]
                    else:
                        return f"无效的标志: {flag}，有效标志: {', '.join(self.FLAGS_MAPPING.keys())}"

            # 执行操作
            return self._execute_regex(pattern, text, operation, replacement, flags)

        except Exception as e:
            return f"执行正则表达式操作时出错: {str(e)}"

    def _execute_regex(
        self,
        pattern: str,
        text: str,
        operation: str,
        replacement: Optional[str],
        flags: int
    ) -> str:
        """执行正则表达式操作"""
        try:
            # 编译正则表达式
            regex = re.compile(pattern, flags)

            # 执行指定操作
            if operation == "match":
                result = regex.match(text)
                if result:
                    return self._format_match_result(result)
                return "没有找到匹配项"

            elif operation == "search":
                result = regex.search(text)
                if result:
                    return self._format_match_result(result)
                return "没有找到匹配项"

            elif operation == "findall":
                results = regex.findall(text)
                if results:
                    return self._format_findall_results(results)
                return "没有找到匹配项"

            elif operation == "sub":
                result = regex.sub(replacement or "", text)
                return f"替换结果: {result}"

        except re.error as e:
            return f"正则表达式错误: {str(e)}"

        except Exception as e:
            return f"执行操作时出错: {str(e)}"

    def _format_match_result(self, match_obj: re.Match) -> str:
        """格式化匹配结果"""
        result = [f"完整匹配: {match_obj.group(0)}"]

        # 添加分组匹配
        for i in range(1, len(match_obj.groups()) + 1):
            result.append(f"分组 {i}: {match_obj.group(i)}")

        # 添加命名分组
        for name, value in match_obj.groupdict().items():
            result.append(f"命名分组 '{name}': {value}")

        # 添加位置信息
        result.append(f"起始位置: {match_obj.start()}")
        result.append(f"结束位置: {match_obj.end()}")

        return "\n".join(result)

    def _format_findall_results(self, results: List) -> str:
        """格式化findall结果"""
        if not results:
            return "没有找到匹配项"

        formatted = [f"找到 {len(results)} 个匹配项:"]

        for i, result in enumerate(results, 1):
            # 处理元组结果（有分组的情况）
            if isinstance(result, tuple):
                group_parts = []
                for j, group in enumerate(result):
                    group_parts.append(f"分组 {j}: {group}")
                formatted.append(f"匹配项 {i}: ({', '.join(group_parts)})")
            else:
                formatted.append(f"匹配项 {i}: {result}")

        return "\n".join(formatted)


@add_attribute("args_schema", RegexToolArgsSchema)
def regex_tool(**kwargs) -> BaseTool:
    """返回正则表达式工具"""
    return RegexTool()
