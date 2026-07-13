#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2025/5/26 10:09
@Author  : Open Source Contributors
@File    : moonshot_ocr.py
"""
import ast
import json
import logging
import os
import tempfile
from pathlib import Path
from typing import Any, Type, Optional

from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool
from openai import OpenAI

from internal.lib.helper import add_attribute
from internal.service.storage import get_runtime_storage_service

# 配置日志
logger = logging.getLogger(__name__)


class MoonshotOCRArgsSchema(BaseModel):
    file_key: str = Field(description="要进行OCR识别的文件Key，来自工作流开始节点的单个文件类型。")


class MoonshotOCRTool(BaseTool):
    """使用月之暗面的OCR功能从图片或文档中提取文本内容"""
    name: str = "moonshot_ocr"
    description: str = "当你想从图片、PDF等文件中识别提取文字内容时可以使用的工具"
    args_schema: Type[BaseModel] = MoonshotOCRArgsSchema

    def _run(self, *args: Any, **kwargs: Any) -> str:
        """使用月之暗面API提取文件中的文本内容"""
        try:
            # 1.获取月之暗面API配置
            moonshot_api_key = os.getenv("MOONSHOT_API_KEY")
            if not moonshot_api_key:
                logger.error("月之暗面API未配置，请先配置MOONSHOT_API_KEY环境变量")
                return "月之暗面API未配置，请先配置MOONSHOT_API_KEY环境变量"

            # 2.从参数中获取文件key
            file_data = kwargs.get("file_key", "")
            if not file_data:
                logger.error("未提供文件参数")
                return "未提供文件参数"

            # 提取文件key
            file_key = self._extract_file_key(file_data)
            if not file_key:
                error_msg = f"无法从参数中提取有效的文件key: {file_data}"
                logger.error(error_msg)
                return error_msg

            # 3.使用临时目录处理文件
            with tempfile.TemporaryDirectory() as temp_dir:
                try:
                    # 创建临时文件路径，保留原始文件名和扩展名
                    file_name = os.path.basename(file_key)
                    file_path = os.path.join(temp_dir, file_name)

                    # 4.从当前存储服务下载文件到临时路径
                    try:
                        get_runtime_storage_service().download_file(file_key, file_path)
                    except Exception as download_error:
                        logger.error(f"从存储服务下载文件失败: {str(download_error)}", exc_info=True)
                        return f"文本提取失败: 无法从存储中下载文件 {file_key}, 错误: {str(download_error)}"

                    # 检查文件是否存在并有内容
                    if not os.path.exists(file_path) or os.path.getsize(file_path) == 0:
                        logger.error(f"下载的文件不存在或为空: {file_path}")
                        return f"文本提取失败: 下载的文件不存在或为空"

                    # 5.使用月之暗面API提取文本
                    client = OpenAI(
                        api_key=moonshot_api_key,
                        base_url="https://api.moonshot.cn/v1",
                    )

                    # 6.使用月之暗面的文件提取API
                    try:
                        file_object = client.files.create(
                            file=Path(file_path),
                            purpose="file-extract"
                        )
                    except Exception as api_error:
                        logger.error(f"月之暗面API调用失败: {str(api_error)}", exc_info=True)
                        return f"文本提取失败: 月之暗面API调用出错 - {str(api_error)}"

                    # 7.获取提取的内容
                    try:
                        file_content = client.files.content(file_id=file_object.id)
                        content_json = json.load(file_content)
                        text_content = content_json.get("content", "")
                    except Exception as extract_error:
                        logger.error(f"获取文本内容失败: {str(extract_error)}", exc_info=True)
                        return f"文本提取失败: 无法从API获取文本内容 - {str(extract_error)}"

                    # 8.删除文件对象
                    try:
                        client.files.delete(file_id=file_object.id)
                    except Exception as delete_error:
                        logger.warning(f"删除月之暗面文件对象失败: {str(delete_error)}")
                        # 不影响主流程，继续返回结果

                    # 9.返回提取的文本内容
                    if not text_content:
                        return "未能从文件中提取到文本内容，请确认文件格式正确且包含可识别的文本"
                    return text_content

                except Exception as e:
                    error_msg = f"文本处理过程中出错: {str(e)}"
                    logger.error(error_msg, exc_info=True)
                    return error_msg

        except Exception as e:
            error_msg = f"文本提取失败: {str(e)}"
            logger.error(error_msg, exc_info=True)
            return error_msg

    def _extract_file_key(self, file_data: Any) -> Optional[str]:
        """从各种可能的文件数据格式中提取文件key

        Args:
            file_data: 可能是字典、字符串或其他格式的文件数据

        Returns:
            提取出的文件key，如果无法提取则返回None
        """
        try:
            # 记录接收到的文件数据类型

            # 1. 处理字典对象
            if isinstance(file_data, dict):
                # 尝试各种可能的字段名
                for key_field in ['key', 'file_key', 'path', 'url', 'file_path']:
                    if key_field in file_data and file_data[key_field]:
                        return file_data[key_field]

                # 如果以上都不匹配，记录整个对象并返回None
                logger.warning(f"无法从字典中找到文件key字段: {file_data}")
                return None

            # 2. 处理字符串类型
            elif isinstance(file_data, str):
                # 2.1 检查是否是JSON或Python字典字符串
                if (file_data.startswith('{') and file_data.endswith('}')) or \
                        (file_data.startswith("{'") and file_data.endswith("'}")):

                    # 尝试作为JSON解析
                    try:
                        json_obj = json.loads(file_data)
                        if isinstance(json_obj, dict):
                            return self._extract_file_key(json_obj)
                    except json.JSONDecodeError:
                        # 尝试使用ast.literal_eval解析Python字典字符串
                        try:
                            py_dict = ast.literal_eval(file_data)
                            if isinstance(py_dict, dict):
                                return self._extract_file_key(py_dict)
                        except (SyntaxError, ValueError):
                            logger.warning(f"无法解析为JSON或Python字典: {file_data}")

                # 2.2 看起来像是直接的文件路径，尝试直接用作key
                if '/' in file_data or '\\' in file_data or '.' in file_data:
                    return file_data

                logger.warning(f"无法从字符串中提取文件key: {file_data}")
                return None

            # 3. 其他类型处理
            else:
                logger.warning(f"不支持的文件数据类型: {type(file_data)}")
                return None

        except Exception as e:
            logger.error(f"提取文件key时出错: {str(e)}", exc_info=True)
            return None


@add_attribute("args_schema", MoonshotOCRArgsSchema)
def moonshot_ocr(**kwargs) -> BaseTool:
    """获取月之暗面OCR文字识别工具"""
    return MoonshotOCRTool()
