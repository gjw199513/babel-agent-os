#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/11 21:43
@Author  : Open Source Contributors
@File    : md_to_xml.py
"""
import re
import xml.dom.minidom
import xml.etree.ElementTree as ET

from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool, ToolException

from internal.lib.helper import add_attribute


class MdToXmlArgsSchema(BaseModel):
    md_text: str = Field(description="要转换为XML的Markdown表格文本")


@add_attribute("args_schema", MdToXmlArgsSchema)
def md_to_xml(**kwargs) -> BaseTool:
    """返回将Markdown表格转换为XML的工具"""
    return MdToXmlTool()


class MdToXmlTool(BaseTool):
    name: str = "md_to_xml"
    description: str = "一个将Markdown表格转换为XML的工具"
    args_schema: type[BaseModel] = MdToXmlArgsSchema

    def _run(self, md_text: str, **kwargs) -> str:
        try:
            if not md_text:
                raise ValueError("输入的Markdown文本为空")

            # 解析Markdown中的表格
            tables = self._extract_tables(md_text)

            if not tables:
                raise ValueError("未在Markdown文本中找到表格")

            # 创建XML根元素
            root = ET.Element("tables")

            for i, table in enumerate(tables):
                # 创建表格元素
                table_element = ET.SubElement(root, "table", {"id": str(i+1)})

                # 添加表头行
                headers_element = ET.SubElement(table_element, "headers")
                for header in table['header']:
                    header_element = ET.SubElement(headers_element, "header")
                    header_element.text = header

                # 添加数据行
                rows_element = ET.SubElement(table_element, "rows")
                for row_data in table['data']:
                    row_element = ET.SubElement(rows_element, "row")

                    # 确保行中的单元格数量与标题数量一致
                    if len(row_data) < len(table['header']):
                        row_data.extend([""] * (len(table['header']) - len(row_data)))
                    elif len(row_data) > len(table['header']):
                        row_data = row_data[:len(table['header'])]

                    # 添加单元格
                    for j, value in enumerate(row_data):
                        cell_element = ET.SubElement(row_element, "cell", {"header": table['header'][j]})
                        cell_element.text = value

            # 将XML树转换为字符串并格式化
            xml_str = ET.tostring(root, encoding='utf-8', method='xml')
            dom = xml.dom.minidom.parseString(xml_str)
            pretty_xml = dom.toprettyxml()

            # 移除多余的空行
            pretty_xml = re.sub(r'\n\s*\n', '\n', pretty_xml)

            return pretty_xml

        except Exception as e:
            raise ToolException(f"将Markdown转换为XML失败: {str(e)}")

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
