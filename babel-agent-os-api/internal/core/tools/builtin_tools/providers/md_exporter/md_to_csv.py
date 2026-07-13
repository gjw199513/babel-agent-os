#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/11 21:43
@Author  : Open Source Contributors
@File    : md_to_csv.py
"""
import io
import re

from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool, ToolException

from internal.lib.helper import add_attribute
from .utils import MDExporterStorage


class MdToCsvArgsSchema(BaseModel):
    md_text: str = Field(description="要转换为CSV的Markdown表格文本")


@add_attribute("args_schema", MdToCsvArgsSchema)
def md_to_csv(**kwargs) -> BaseTool:
    """返回将Markdown表格转换为CSV的工具"""
    return MdToCsvTool()


class MdToCsvTool(BaseTool):
    name: str = "md_to_csv"
    description: str = "一个将Markdown表格转换为CSV的工具"
    args_schema: type[BaseModel] = MdToCsvArgsSchema

    def _run(self, md_text: str, **kwargs) -> str:
        try:
            # 只有在工具被调用时才导入
            import csv

            if not md_text:
                raise ValueError("输入的Markdown文本为空")

            # 解析Markdown中的表格
            tables = self._extract_tables(md_text)

            if not tables:
                raise ValueError("未在Markdown文本中找到表格")

            # 目前仅处理第一个表格
            table = tables[0]

            # 创建CSV
            output = io.StringIO()
            writer = csv.writer(output)

            # 写入标题行
            writer.writerow(table['header'])

            # 写入数据行
            for row in table['data']:
                writer.writerow(row)

            # 获取CSV内容
            csv_content = output.getvalue()

            # 如果有多个表格，提示用户
            note = ""
            if len(tables) > 1:
                note = f"注意：文本中包含多个表格，只转换了第一个表格。共找到{len(tables)}个表格。"

            # 获取存储服务实例
            storage = MDExporterStorage.get_instance()
            # 确保存储桶存在
            storage.ensure_bucket_exists()

            # 处理CSV文件名
            file_name = "data.csv"
            if table.get('header') and len(table['header']) > 0:
                first_column = table['header'][0].lower()
                if first_column and len(first_column) < 30:  # 避免文件名过长
                    safe_name = re.sub(r'[^\w\s-]', '', first_column).strip().replace(' ', '_')
                    if safe_name:
                        file_name = f"{safe_name}.csv"

            # 保存文件并获取URL
            file_url = storage.save_file_and_get_url(
                content=csv_content,
                file_name=file_name,
                content_type="text/csv"
            )

            if note:
                return f"{file_url}\n{note}"
            return file_url

        except Exception as e:
            raise ToolException(f"将Markdown转换为CSV失败: {str(e)}")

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
