#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/12/18 12:14
@Author  : Open Source Contributors
@File    : field_extractor_node.py
"""
import logging
import time
import traceback
from typing import Any, List, Optional

from langchain_core.runnables import RunnableConfig

from internal.core.workflow.entities.node_entity import NodeResult, NodeStatus
from internal.core.workflow.entities.workflow_entity import WorkflowState
from internal.core.workflow.nodes import BaseNode
from internal.core.workflow.utils.helper import extract_variables_from_state
from .field_extractor_entity import FieldExtractorNodeData, DataFormatType

# 配置日志
logger = logging.getLogger(__name__)


class FieldExtractorNode(BaseNode):
    """字段提取器节点，用于从不同格式的数据中提取字段"""
    node_data: FieldExtractorNodeData

    def __init__(self, node_data: FieldExtractorNodeData):
        """初始化字段提取器节点

        Args:
            node_data: 节点数据
        """
        super().__init__(node_data=node_data)

    def invoke(self, state: WorkflowState, config: Optional[RunnableConfig] = None) -> WorkflowState:
        """字段提取器节点调用函数，根据配置提取字段并返回结果"""
        # 1.记录开始时间
        start_at = time.perf_counter()

        import json

        try:
            # 2.提取节点中的输入数据
            inputs_dict = extract_variables_from_state(self.node_data.inputs, state)
            logger.debug(f"字段提取器节点[{self.node_data.id}]的输入数据: {inputs_dict}")

            # 3.处理每个输入并执行提取
            result = None
            for input_name, input_content in inputs_dict.items():
                # 跳过空值
                if input_content is None:
                    logger.debug(f"字段提取器节点[{self.node_data.id}]输入'{input_name}'为空，跳过处理")
                    continue

                # 转为字符串格式
                if not isinstance(input_content, str):
                    try:
                        input_content = json.dumps(input_content, ensure_ascii=False)
                        logger.debug(f"字段提取器节点[{self.node_data.id}]将非字符串输入'{input_name}'转换为JSON字符串")
                    except Exception as e:
                        logger.warning(f"字段提取器节点[{self.node_data.id}]JSON转换异常: {str(e)}")
                        input_content = str(input_content)

                logger.debug(
                    f"字段提取器节点[{self.node_data.id}]处理输入'{input_name}'，格式类型: {self.node_data.input_format}，提取路径: {self.node_data.extraction_path}")

                # 从当前输入尝试提取字段
                extracted_result = self._extract_field(
                    content=input_content,
                    format_type=self.node_data.input_format,
                    extraction_path=self.node_data.extraction_path,
                    default_value=self.node_data.default_value,
                    array_handling=self.node_data.array_handling,
                    join_delimiter=self.node_data.join_delimiter
                )

                # 如果提取成功，使用该结果并停止进一步处理
                if extracted_result is not None and extracted_result != self.node_data.default_value:
                    logger.debug(f"字段提取器节点[{self.node_data.id}]提取成功，结果类型: {type(extracted_result)}")
                    result = extracted_result
                    break
                else:
                    logger.debug(f"字段提取器节点[{self.node_data.id}]从输入'{input_name}'提取失败或返回默认值")

            # 4.提取并构建输出数据结构
            outputs = {}
            output_name = self.node_data.outputs[0].name if self.node_data.outputs else "output"
            outputs[output_name] = result

            # 5.构建响应状态并返回
            node_result = NodeResult(
                node_data=self.node_data,
                status=NodeStatus.SUCCEEDED,
                inputs=inputs_dict,
                outputs=outputs,
                latency=(time.perf_counter() - start_at),
            )

            logger.info(f"字段提取器节点[{self.node_data.id}]执行成功，耗时: {node_result.latency:.4f}秒")

            return {
                "node_results": [node_result]
            }
        except Exception as e:
            logger.error(f"字段提取器节点[{self.node_data.id}]执行失败: {str(e)}")
            logger.error(f"异常堆栈: {traceback.format_exc()}")

            # 返回失败状态
            return {
                "node_results": [
                    NodeResult(
                        node_data=self.node_data,
                        status=NodeStatus.FAILED,
                        inputs=inputs_dict if 'inputs_dict' in locals() else {},
                        outputs={},
                        error=str(e),
                        latency=(time.perf_counter() - start_at),
                    )
                ]
            }

    def _extract_field(
            self,
            content: str,
            format_type: DataFormatType,
            extraction_path: str,
            default_value: Optional[str] = None,
            array_handling: str = "all",
            join_delimiter: str = ","
    ) -> Any:
        """根据不同格式提取字段

        Args:
            content: 输入内容
            format_type: 格式类型
            extraction_path: 提取路径
            default_value: 提取失败时的默认值
            array_handling: 数组处理方式
            join_delimiter: 连接分隔符

        Returns:
            提取的结果
        """
        # 检查路径是否为空
        if not extraction_path:
            logger.warning(f"字段提取器节点[{self.node_data.id}]提取路径为空")
            return default_value

        try:
            logger.debug(f"字段提取器节点[{self.node_data.id}]开始执行提取，格式:{format_type}, 路径:{extraction_path}")

            if format_type == DataFormatType.JSON:
                return self._extract_from_json(content, extraction_path, default_value, array_handling, join_delimiter)
            elif format_type == DataFormatType.XML:
                return self._extract_from_xml(content, extraction_path, default_value, array_handling, join_delimiter)
            elif format_type == DataFormatType.TEXT:
                return self._extract_from_text(content, extraction_path, default_value)
            elif format_type == DataFormatType.CSV:
                return self._extract_from_csv(content, extraction_path, default_value, array_handling, join_delimiter)
            elif format_type == DataFormatType.MARKDOWN:
                return self._extract_from_markdown(content, extraction_path, default_value, array_handling,
                                                   join_delimiter)
            else:
                logger.warning(f"字段提取器节点[{self.node_data.id}]不支持的格式类型: {format_type}")
                return default_value
        except Exception as e:
            logger.exception(f"字段提取器节点[{self.node_data.id}]提取字段时发生错误: {str(e)}")
            logger.error(f"异常堆栈: {traceback.format_exc()}")
            return default_value

    def _extract_from_json(
            self,
            content: str,
            json_path: str,
            default_value: Optional[str] = None,
            array_handling: str = "all",
            join_delimiter: str = ","
    ) -> Any:
        """从JSON中提取字段

        Args:
            content: JSON字符串
            json_path: JSONPath表达式
            default_value: 提取失败时的默认值
            array_handling: 数组处理方式
            join_delimiter: 连接分隔符

        Returns:
            提取的结果
        """
        try:
            # 导入jsonpath-ng库
            import json
            import jsonpath_ng.ext as jsonpath

            # 解析JSON内容
            data = json.loads(content)

            # 应用JSONPath表达式
            jsonpath_expr = jsonpath.parse(json_path)
            results = [match.value for match in jsonpath_expr.find(data)]

            # 记录提取结果
            logger.debug(f"字段提取器节点[{self.node_data.id}]JSON提取结果: {results}")

            # 处理结果
            return self._handle_results(results, default_value, array_handling, join_delimiter)
        except json.JSONDecodeError:
            logger.error(f"字段提取器节点[{self.node_data.id}]无效的JSON内容: {content[:100]}...")
            return default_value
        except Exception as e:
            logger.exception(f"字段提取器节点[{self.node_data.id}]从JSON提取字段时发生错误: {str(e)}")
            return default_value

    def _extract_from_xml(
            self,
            content: str,
            xpath: str,
            default_value: Optional[str] = None,
            array_handling: str = "all",
            join_delimiter: str = ","
    ) -> Any:
        """从XML中提取字段

        Args:
            content: XML字符串
            xpath: XPath表达式
            default_value: 提取失败时的默认值
            array_handling: 数组处理方式
            join_delimiter: 连接分隔符

        Returns:
            提取的结果
        """
        try:
            # 导入XML处理模块
            import xml.etree.ElementTree as ET

            # 解析XML内容
            root = ET.fromstring(content)

            # 应用XPath表达式
            results = root.findall(xpath)

            # 提取元素文本内容
            text_results = [elem.text for elem in results if elem.text is not None]

            # 记录提取结果
            logger.debug(f"字段提取器节点[{self.node_data.id}]XML提取结果: {text_results}")

            # 处理结果
            return self._handle_results(text_results, default_value, array_handling, join_delimiter)
        except Exception as e:
            logger.exception(f"字段提取器节点[{self.node_data.id}]从XML提取字段时发生错误: {str(e)}")
            return default_value

    def _extract_from_text(
            self,
            content: str,
            regex_pattern: str,
            default_value: Optional[str] = None
    ) -> str:
        """从文本中通过正则表达式提取内容

        Args:
            content: 文本内容
            regex_pattern: 正则表达式
            default_value: 提取失败时的默认值

        Returns:
            提取的结果
        """
        try:
            import re

            matches = re.findall(regex_pattern, content, re.DOTALL)
            logger.debug(f"字段提取器节点[{self.node_data.id}]正则表达式提取结果: {matches}")

            if matches:
                if isinstance(matches[0], tuple):
                    # 如果正则表达式包含捕获组，matches[0]会是一个元组
                    return matches[0][0]
                return matches[0]
            return default_value
        except Exception as e:
            logger.exception(f"字段提取器节点[{self.node_data.id}]从文本提取字段时发生错误: {str(e)}")
            return default_value

    def _extract_from_csv(
            self,
            content: str,
            column_spec: str,
            default_value: Optional[str] = None,
            array_handling: str = "all",
            join_delimiter: str = ","
    ) -> Any:
        """从CSV中提取字段

        Args:
            content: CSV内容
            column_spec: 列规格，例如"A1:B2"表示提取A1到B2的单元格
            default_value: 提取失败时的默认值
            array_handling: 数组处理方式
            join_delimiter: 连接分隔符

        Returns:
            提取的结果
        """
        try:
            import csv
            import io
            import re

            # 解析列规格
            if ":" in column_spec:
                # 范围提取，例如"A1:B2"
                start, end = column_spec.split(":")
                start_col, start_row = self._parse_cell_reference(start)
                end_col, end_row = self._parse_cell_reference(end)
            else:
                # 单个单元格或列，例如"A1"或"A"
                if any(c.isdigit() for c in column_spec):
                    # 单个单元格，例如"A1"
                    col, row = self._parse_cell_reference(column_spec)
                    start_col, start_row = col, row
                    end_col, end_row = col, row
                else:
                    # 整列，例如"A"
                    col = self._column_letter_to_index(column_spec)
                    start_col, start_row = col, 0
                    end_col, end_row = col, float('inf')  # 到最后一行

            logger.debug(
                f"字段提取器节点[{self.node_data.id}]CSV列规格解析: 从({start_col},{start_row})到({end_col},{end_row})")

            # 解析CSV内容
            csv_reader = csv.reader(io.StringIO(content))
            rows = list(csv_reader)

            # 提取指定范围的值
            results = []
            for i, row in enumerate(rows):
                if i < start_row:
                    continue
                if i > end_row and end_row != float('inf'):
                    break

                for j, cell in enumerate(row):
                    if j < start_col:
                        continue
                    if j > end_col:
                        break

                    results.append(cell)

            logger.debug(f"字段提取器节点[{self.node_data.id}]CSV提取结果: {results}")

            # 处理结果
            return self._handle_results(results, default_value, array_handling, join_delimiter)
        except Exception as e:
            logger.exception(f"字段提取器节点[{self.node_data.id}]从CSV提取字段时发生错误: {str(e)}")
            return default_value

    def _parse_cell_reference(self, cell_ref: str) -> tuple[int, int]:
        """解析单元格引用，如A1转换为(0,0)"""
        import re

        match = re.match(r"([A-Za-z]+)([0-9]+)", cell_ref)
        if not match:
            raise ValueError(f"无效的单元格引用: {cell_ref}")

        col_str, row_str = match.groups()
        col = self._column_letter_to_index(col_str)
        row = int(row_str) - 1  # 行号从0开始

        return col, row

    def _column_letter_to_index(self, col_str: str) -> int:
        """将列字母转换为索引，如A->0, B->1, Z->25, AA->26"""
        col_str = col_str.upper()
        result = 0
        for c in col_str:
            result = result * 26 + (ord(c) - ord('A') + 1)
        return result - 1  # 索引从0开始

    def _extract_from_markdown(
            self,
            content: str,
            selector: str,
            default_value: Optional[str] = None,
            array_handling: str = "all",
            join_delimiter: str = ","
    ) -> Any:
        """从Markdown中提取字段

        Args:
            content: Markdown内容
            selector: 选择器，支持以下格式:
                      - heading:{level}:{title} - 提取指定标题下的内容
                      - list:{n} - 提取第n个列表的所有项
                      - table:{n}:{row},{col} - 提取第n个表格的指定单元格
            default_value: 提取失败时的默认值
            array_handling: 数组处理方式
            join_delimiter: 连接分隔符

        Returns:
            提取的结果
        """
        try:
            import re

            results = []
            # 解析选择器
            if selector.startswith("heading:"):
                # 提取指定标题下的内容
                _, level, title = selector.split(":", 2)
                heading_pattern = "^" + "#" * int(level) + r"\s+" + re.escape(title) + r"\s*$"
                content_blocks = re.split(r"^#{1,6}\s+", content, flags=re.MULTILINE)

                for i, block in enumerate(content_blocks):
                    if i > 0:  # 跳过第一个（通常是文档开头到第一个标题）
                        header = re.search(r"^(.*?)$", block, re.MULTILINE)
                        if header and re.match(heading_pattern, "#" * int(level) + " " + header.group(1), re.MULTILINE):
                            results.append(re.sub(r"^.*?$", "", block, count=1, flags=re.MULTILINE).strip())

            elif selector.startswith("list:"):
                # 提取指定列表的所有项
                _, list_num = selector.split(":")
                list_num = int(list_num)

                # 查找所有列表
                list_pattern = r"(?:^[ \t]*[-*+][ \t]+.+(?:\n[ \t]+.+)*(?:\n|$))+"
                lists = re.findall(list_pattern, content, re.MULTILINE)

                if list_num <= len(lists):
                    # 提取列表项
                    list_items = re.findall(r"^[ \t]*[-*+][ \t]+(.*?)(?:\n|$)", lists[list_num - 1], re.MULTILINE)
                    results.extend(list_items)

            elif selector.startswith("table:"):
                # 提取指定表格的内容
                parts = selector.split(":")
                if len(parts) >= 3:
                    _, table_num, cell_spec = parts
                    table_num = int(table_num)

                    # 找到所有表格
                    table_pattern = r"(?:^\|.+\|[ \t]*$\n)+(?:^\|[ :]*[-]+[:]*\|[ \t]*$\n)(?:^\|.+\|[ \t]*$\n)+"
                    tables = re.findall(table_pattern, content, re.MULTILINE)

                    if table_num <= len(tables):
                        table = tables[table_num - 1]

                        # 提取表格行
                        rows = re.findall(r"^\|(.*)\|[ \t]*$", table, re.MULTILINE)

                        # 移除分隔行（通常是第二行，包含 ----- 的行）
                        rows = [row for row in rows if not re.match(r"^[ :]*[-]+[:]*$", row.strip())]

                        # 解析单元格规格
                        if "," in cell_spec:
                            row_idx, col_idx = map(int, cell_spec.split(","))

                            if 0 <= row_idx < len(rows):
                                cells = [cell.strip() for cell in rows[row_idx].split("|")]
                                if 0 <= col_idx < len(cells):
                                    results.append(cells[col_idx])
                        else:
                            # 提取整个表格内容
                            for row in rows:
                                cells = [cell.strip() for cell in row.split("|")]
                                results.extend(cells)

            logger.debug(f"字段提取器节点[{self.node_data.id}]Markdown提取结果: {results}")

            # 处理结果
            return self._handle_results(results, default_value, array_handling, join_delimiter)

        except Exception as e:
            logger.exception(f"字段提取器节点[{self.node_data.id}]从Markdown提取字段时发生错误: {str(e)}")
            return default_value

    def _handle_results(
            self,
            results: List[Any],
            default_value: Optional[str],
            array_handling: str,
            join_delimiter: str
    ) -> Any:
        """处理提取结果

        Args:
            results: 提取的结果列表
            default_value: 提取失败时的默认值
            array_handling: 数组处理方式
            join_delimiter: 连接分隔符

        Returns:
            处理后的结果
        """
        if not results:
            logger.debug(f"字段提取器节点[{self.node_data.id}]提取结果为空，返回默认值: {default_value}")
            return default_value

        logger.debug(f"字段提取器节点[{self.node_data.id}]处理提取结果，数组处理方式: {array_handling}")

        if array_handling == "first":
            return results[0]
        elif array_handling == "last":
            return results[-1]
        elif array_handling == "join":
            # 将结果转换为字符串并连接
            str_results = [str(item) for item in results]
            return join_delimiter.join(str_results)
        else:  # "all" 或其他值
            # 如果只有一个结果，则直接返回该结果
            if len(results) == 1:
                return results[0]
            # 否则返回所有结果
            return results
