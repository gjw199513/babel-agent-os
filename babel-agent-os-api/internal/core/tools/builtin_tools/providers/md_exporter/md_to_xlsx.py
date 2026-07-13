#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/11 21:43
@Author  : Open Source Contributors
@File    : md_to_xlsx.py
"""
import io
import re

from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool, ToolException

from internal.lib.helper import add_attribute
from .utils import MDExporterStorage


class MdToXlsxArgsSchema(BaseModel):
    md_text: str = Field(description="要转换为Excel表格的Markdown文本内容（需要包含表格）")


@add_attribute("args_schema", MdToXlsxArgsSchema)
def md_to_xlsx(**kwargs) -> BaseTool:
    """返回将Markdown表格转换为Excel的工具"""
    return MdToXlsxTool()


class MdToXlsxTool(BaseTool):
    name: str = "md_to_xlsx"
    description: str = "一个将Markdown表格转换为Excel表格的工具"
    args_schema: type[BaseModel] = MdToXlsxArgsSchema

    def _run(self, md_text: str, **kwargs) -> str:
        try:
            # 只有在工具被调用时才导入
            import pandas as pd

            if not md_text:
                raise ValueError("输入的Markdown文本为空")

            # 解析Markdown中的表格
            tables = self._extract_tables(md_text)

            if not tables:
                raise ValueError("未在Markdown文本中找到表格")

            # 创建Excel文件
            output = io.BytesIO()

            with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
                for i, table in enumerate(tables):
                    df = pd.DataFrame(table['data'], columns=table['header'])
                    sheet_name = f"Table{i+1}" if len(tables) > 1 else "Sheet1"
                    df.to_excel(writer, sheet_name=sheet_name, index=False)

                    # 自动调整列宽
                    worksheet = writer.sheets[sheet_name]
                    for j, col in enumerate(df.columns):
                        max_len = max(
                            df[col].astype(str).map(len).max(),
                            len(str(col))
                        )
                        worksheet.set_column(j, j, max_len + 2)

            # 获取生成的Excel文件内容
            output.seek(0)

            # 获取存储服务实例
            storage = MDExporterStorage.get_instance()
            # 确保存储桶存在
            storage.ensure_bucket_exists()

            # 保存文件并获取URL
            file_url = storage.save_file_and_get_url(
                content=output.getvalue(),
                file_name="data.xlsx",
                content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            )

            return file_url

        except Exception as e:
            raise ToolException(f"将Markdown转换为Excel表格失败: {str(e)}")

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
