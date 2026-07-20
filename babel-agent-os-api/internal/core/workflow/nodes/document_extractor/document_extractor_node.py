#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/10/31 15:38
@Author  : Open Source Contributors
@File    : document_extractor_node.py
"""
import os
import tempfile
import time
from typing import Any, Dict, Optional, Union, List
import json
import ast

from pydantic import ConfigDict
from langchain_core.runnables import RunnableConfig

from internal.core.workflow.entities.node_entity import NodeResult, NodeStatus
from internal.core.workflow.entities.workflow_entity import WorkflowState
from internal.core.workflow.nodes.base_node import BaseNode
from internal.core.workflow.utils.helper import extract_variables_from_state
from internal.model import UploadFile
from .document_extractor_entity import DocumentExtractorNodeData

# 尝试获取应用上下文
try:
    from internal.context import app_context
    has_app_context = True
except ImportError:
    has_app_context = False

# 创建一个全局存储服务变量
_storage_service = None

def get_storage_service():
    """获取存储服务的单例实例"""
    global _storage_service

    if _storage_service is not None:
        return _storage_service

    # 尝试多种方式获取存储服务
    try:
        if has_app_context:
            _storage_service = app_context.get_instance("storage_service")
            return _storage_service
    except Exception as e:
        print(f"通过app_context获取存储服务失败: {e}")

    try:
        # 尝试从当前Flask应用获取
        from flask import current_app
        if hasattr(current_app, 'storage_service'):
            _storage_service = current_app.storage_service
            return _storage_service
    except Exception as e:
        print(f"通过Flask current_app获取存储服务失败: {e}")

    # 最后使用运行时存储服务
    try:
        from internal.service.storage import get_runtime_storage_service
        _storage_service = get_runtime_storage_service()
        return _storage_service
    except Exception as e:
        print(f"通过运行时配置获取存储服务失败: {e}")

    # 备用方案：返回None
    return None

class DocumentExtractorNode(BaseNode):
    """文档提取器节点，用于从上传的文件中提取文本内容"""
    node_data: DocumentExtractorNodeData

    model_config = ConfigDict(arbitrary_types_allowed=True, extra="allow")

    def __init__(self, node_data: DocumentExtractorNodeData, **kwargs: Any):
        """初始化文档提取器节点

        Args:
            node_data: 节点数据
            **kwargs: 其他参数
        """
        # 调用父类初始化
        super().__init__(node_data=node_data)

    def invoke(self, state: WorkflowState, config: Optional[RunnableConfig] = None) -> WorkflowState:
        """调用文档提取器节点处理传入的文件

        Args:
            state: 工作流状态
            config: 可选的运行配置

        Returns:
            更新后的工作流状态
        """
        start_at = time.perf_counter()

        try:
            # 1. 获取输入参数
            inputs_dict = extract_variables_from_state(self.node_data.inputs, state)
            files_data = inputs_dict.get("files", None)

            # 2. 处理文件数据（单个文件或文件列表）
            result_texts = []
            processed_count = 0
            failed_count = 0

            if files_data:
                # 规范化数据为列表形式，确保统一处理
                file_items = []

                # 如果已经是列表，直接使用
                if isinstance(files_data, list):
                    file_items = files_data
                # 如果是字符串形式的列表，尝试解析
                elif isinstance(files_data, str):
                    # 检查是否是JSON数组
                    if files_data.startswith('[') and files_data.endswith(']'):
                        try:
                            parsed_items = json.loads(files_data)
                            if isinstance(parsed_items, list):
                                file_items = parsed_items
                        except Exception:
                            # 尝试使用ast解析
                            try:
                                parsed_items = ast.literal_eval(files_data)
                                if isinstance(parsed_items, list):
                                    file_items = parsed_items
                                else:
                                    file_items = [files_data]
                            except Exception:
                                file_items = [files_data]  # 回退到单文件处理
                    else:
                        # 单个字符串
                        file_items = [files_data]
                # 其他情况当作单个文件处理
                else:
                    file_items = [files_data]

                # 处理每个文件项
                for file_item in file_items:
                    text = self._process_file_item(file_item)
                    if text:
                        result_texts.append(text)
                        processed_count += 1
                    else:
                        failed_count += 1

            # 3. 准备元数据信息
            metadata = {
                "total_documents": len(result_texts),
                "processed_count": processed_count,
                "failed_count": failed_count
            }

            # 4. 准备输出
            outputs = {
                "contents": result_texts,
                "metadata": metadata
            }

            # 5. 返回成功状态
            return {
                "node_results": [
                    NodeResult(
                        node_data=self.node_data,
                        status=NodeStatus.SUCCEEDED,
                        inputs={
                            "files": files_data
                        },
                        outputs=outputs,
                        latency=(time.perf_counter() - start_at),
                    )
                ]
            }

        except Exception as e:
            # 处理错误情况
            return {
                "node_results": [
                    NodeResult(
                        node_data=self.node_data,
                        status=NodeStatus.FAILED,
                        error=str(e),
                        latency=(time.perf_counter() - start_at),
                    )
                ]
            }

    def _process_file_item(self, file_item: Union[Dict[str, Any], Any]) -> Optional[str]:
        """处理单个文件项

        Args:
            file_item: 文件项数据，可能是字典、UploadFile模型对象或其他类型

        Returns:
            提取的文本内容，如果处理失败则返回None
        """
        try:
            # 1. 如果是字典对象，直接提取key字段
            if isinstance(file_item, dict):
                # 尝试从不同的字段获取文件key
                file_key = None

                # 尝试各种可能的键名
                for key_field in ['key', 'file_key', 'path', 'url', 'file_path']:
                    if key_field in file_item and file_item[key_field]:
                        file_key = file_item[key_field]
                        break

                # 如果没有找到有效的key，返回None
                if not file_key:
                    return None

                # 提取文本
                return self._extract_text_from_file(file_key)

            # 2. 处理UploadFile模型对象
            elif isinstance(file_item, UploadFile):
                return self._extract_text_from_file(file_item.key)

            # 3. 处理字符串形式的输入
            elif isinstance(file_item, str):
                # 3.1 检查是否是JSON或Python字典字符串
                if (file_item.startswith('{') and file_item.endswith('}')) or \
                   (file_item.startswith("{'") and file_item.endswith("'}")):

                    # 尝试作为JSON解析
                    try:
                        json_obj = json.loads(file_item)
                        if isinstance(json_obj, dict) and 'key' in json_obj:
                            file_key = json_obj['key']
                            return self._extract_text_from_file(file_key)
                    except json.JSONDecodeError:
                        # 尝试使用ast.literal_eval解析Python字典字符串
                        try:
                            py_dict = ast.literal_eval(file_item)
                            if isinstance(py_dict, dict) and 'key' in py_dict:
                                file_key = py_dict['key']
                                return self._extract_text_from_file(file_key)
                        except (SyntaxError, ValueError):
                            pass

                # 3.2 看起来像是直接的文件路径，尝试直接用作key
                if '/' in file_item or '\\' in file_item or '.' in file_item:
                    return self._extract_text_from_file(file_item)

                # 3.3 其他情况的字符串处理
                return None

            # 4. 其他类型，无法处理
            return None
        except Exception:
            # 处理错误，但不中断整个流程
            return None

    def _extract_text_from_file(self, file_key: str) -> str:
        """从文件中提取文本内容

        Args:
            file_key: 文件在存储服务中的键名

        Returns:
            文件的文本内容
        """
        # 1. 创建临时目录
        with tempfile.TemporaryDirectory() as temp_dir:
            try:
                # 延迟导入，避免工作流节点注册阶段与 internal.service 的应用级导入互相循环。
                from internal.core.file_extractor import FileExtractor

                # 2. 构建临时文件路径
                file_path = os.path.join(temp_dir, os.path.basename(file_key))

                # 3. 下载文件到临时目录
                storage_service = get_storage_service()
                if storage_service is None:
                    raise Exception("无法获取存储服务")
                storage_service.download_file(file_key, file_path)

                # 4. 使用FileExtractor的类方法加载文件内容
                result = FileExtractor.load_from_file(file_path, return_text=True, is_unstructured=True)
                return result
            except Exception as e:
                raise e
