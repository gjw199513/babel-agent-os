#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/12 10:15
@Author  : Open Source Contributors
@File    : json_parser.py
"""
import json
import logging
from typing import Any, Dict, List, Optional, Union

from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool, Tool, StructuredTool

from internal.lib.helper import add_attribute


# 配置日志
logger = logging.getLogger(__name__)


class JsonParserInput(BaseModel):
    content: str = Field(description="需要解析的JSON字符串内容")
    json_path: str = Field(description="JSONPath表达式，用于从JSON内容中提取数据，例如 '$.store.book[0].title'")


def _run(content: str, json_path: str) -> str:
    """运行JSON解析工具"""
    logger.info(f"_run方法被调用：content={content}, json_path={json_path}")
    try:
        import jsonpath_ng.ext as jsonpath

        # 解析JSON内容
        data = json.loads(content)

        # 应用JSONPath表达式
        jsonpath_expr = jsonpath.parse(json_path)
        results = [match.value for match in jsonpath_expr.find(data)]

        # 格式化结果
        if not results:
            return "未找到匹配的数据"

        if len(results) == 1:
            result = results[0]
            if isinstance(result, (dict, list)):
                return json.dumps(result, ensure_ascii=False, indent=2)
            return str(result)
        else:
            return json.dumps(results, ensure_ascii=False, indent=2)
    except json.JSONDecodeError:
        logger.error(f"无效的JSON内容: {content}")
        return "无效的JSON内容"
    except Exception as e:
        logger.exception(f"处理JSON时出错: {str(e)}")
        return f"处理JSON时出错: {str(e)}"


def json_parser_run(content: str, json_path: str) -> str:
    """JSON解析器主函数"""
    logger.info(f"json_parser_run被调用: content={content}, json_path={json_path}")
    return _run(content, json_path)


@add_attribute("args_schema", JsonParserInput)
def json_parser(**kwargs) -> BaseTool:
    """返回JSON解析工具"""
    logger.info("json_parser函数被调用")

    # 创建StructuredTool而不是BaseTool
    return StructuredTool.from_function(
        func=json_parser_run,
        name="json_parser",
        description="使用JSONPath从JSON字符串中提取数据",
        args_schema=JsonParserInput
    )