#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/11 21:43
@Author  : Open Source Contributors
@File    : md_to_json.py
"""
import json
import re

from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool, ToolException

from internal.lib.helper import add_attribute


class MdToJsonArgsSchema(BaseModel):
    md_text: str = Field(description="要转换为JSON的Markdown表格文本")


@add_attribute("args_schema", MdToJsonArgsSchema)
def md_to_json(**kwargs) -> BaseTool:
    """返回将Markdown表格转换为JSON的工具"""
    return MdToJsonTool()


class MdToJsonTool(BaseTool):
    name: str = "md_to_json"
    description: str = "一个将Markdown表格转换为JSON的工具"
    args_schema: type[BaseModel] = MdToJsonArgsSchema

    def _run(self, md_text: str, **kwargs) -> str:
        try:
            if not md_text:
                raise ValueError("输入的Markdown文本为空")

            # 解析Markdown中的表格
            tables = self._extract_tables(md_text)

            if not tables:
                raise ValueError("未在Markdown文本中找到表格")

            # 将表格转换为JSON
            result = []

            for table in tables:
                headers = table['header']
                rows = []

                for row_data in table['data']:
                    # 确保行中的单元格数量与标题数量一致
                    if len(row_data) < len(headers):
                        row_data.extend([""] * (len(headers) - len(row_data)))
                    elif len(row_data) > len(headers):
                        row_data = row_data[:len(headers)]

                    # 创建行对象
                    row = {}
                    for i, header in enumerate(headers):
                        row[header] = row_data[i]

                    rows.append(row)

                result.append(rows)

            # 如果只有一个表格，则只返回该表格的数据
            if len(result) == 1:
                result = result[0]

            # 转换为格式化的JSON字符串
            json_str = json.dumps(result, ensure_ascii=False, indent=2)
            return json_str

        except Exception as e:
            raise ToolException(f"将Markdown转换为JSON失败: {str(e)}")

    def _extract_tables(self, md_text):
        """从Markdown文本中提取所有表格"""
        tables = []
        table_pattern = r'\|(.+)\|\s*\n\|[-:\|\s]+\|\s*\n(\|.+\|\s*\n)+'

        for table_match in re.finditer(table_pattern, md_text):
            table_str = table_match.group(0)
            lines = table_str.strip().split('\n')

            # 提取标题行
            header = [cell.strip() for cell in lines[0].split('|')[1:-1]]

            # 跳过分隔行
            data = []
            for row in lines[2:]:
                cells = [cell.strip() for cell in row.split('|')[1:-1]]
                data.append(cells)

            tables.append({'header': header, 'data': data})

        return tables
