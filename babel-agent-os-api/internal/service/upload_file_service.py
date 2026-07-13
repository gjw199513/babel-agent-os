#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/10/10 15:46
@Author  : Open Source Contributors
@File    : upload_file_service.py
"""
import base64
import json
import logging
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Any, Optional

from injector import inject
from openai import OpenAI

from internal.lib.image_text_detector import text_detector
from internal.model import UploadFile
from pkg.sqlalchemy import SQLAlchemy
from .base_service import BaseService

logger = logging.getLogger(__name__)


@inject
@dataclass
class UploadFileService(BaseService):
    """上传文件记录服务"""
    db: SQLAlchemy

    def create_upload_file(self, **kwargs) -> UploadFile:
        """创建文件上传记录"""
        return self.create(UploadFile, **kwargs)

    def get_file_by_key(self, key: str) -> Optional[UploadFile]:
        """根据文件key获取上传文件记录"""
        # 查询数据库中匹配key的文件记录
        upload_file = self.db.session.query(UploadFile).filter(UploadFile.key == key).first()
        return upload_file

    # HTML转图片功能已移至前端使用modern-screenshot实现

    def check_image_has_text(self, file_path: str) -> Dict[str, Any]:
        """
        检查图片是否包含文字

        Args:
            file_path: 图片文件路径

        Returns:
            Dict[str, Any]: 检测结果，包含以下字段：
                - success: 是否成功完成检测
                - has_text: 是否包含文字
                - error: 错误信息，如果检测成功则为None
                - file_name: 文件名
        """
        # 使用文字检测工具检测图片
        result = text_detector.check_image_text(file_path)
        return result

    def recognize_image_text(self, file_path: str) -> Dict[str, Any]:
        """
        识别图片中的文字内容（OCR）

        Args:
            file_path: 图片文件路径

        Returns:
            Dict[str, Any]: 识别结果，包含以下字段：
                - success: 是否成功识别
                - text: 识别出的文字内容
                - error: 错误信息，如果识别成功则为None
                - file_name: 文件名
        """
        try:
            # 使用月之暗面的OCR功能从图片中提取文本内容
            # 1.获取月之暗面API配置
            moonshot_api_key = os.getenv("MOONSHOT_API_KEY")
            if not moonshot_api_key:
                logger.error("月之暗面API未配置，请先配置MOONSHOT_API_KEY环境变量")
                return {
                    "success": False,
                    "text": "",
                    "error": "月之暗面API未配置，请先配置MOONSHOT_API_KEY环境变量",
                    "file_name": os.path.basename(file_path)
                }

            # 2.检查文件是否存在
            if not os.path.exists(file_path) or os.path.getsize(file_path) == 0:
                error_msg = "文件不存在或为空"
                logger.error(error_msg)
                return {
                    "success": False,
                    "text": "",
                    "error": error_msg,
                    "file_name": os.path.basename(file_path)
                }

            # 3.使用月之暗面API提取文本
            client = OpenAI(
                api_key=moonshot_api_key,
                base_url="https://api.moonshot.cn/v1",
            )

            # 4.使用月之暗面的文件提取API
            try:
                file_object = client.files.create(
                    file=Path(file_path),
                    purpose="file-extract"
                )
            except Exception as api_error:
                logger.error(f"月之暗面API调用失败: {str(api_error)}", exc_info=True)
                return {
                    "success": False,
                    "text": "",
                    "error": f"月之暗面API调用出错 - {str(api_error)}",
                    "file_name": os.path.basename(file_path)
                }

            # 5.获取提取的内容
            try:
                file_content = client.files.content(file_id=file_object.id)
                content_json = json.load(file_content)
                text_content = content_json.get("content", "")
            except Exception as extract_error:
                logger.error(f"获取文本内容失败: {str(extract_error)}", exc_info=True)
                return {
                    "success": False,
                    "text": "",
                    "error": f"无法从API获取文本内容 - {str(extract_error)}",
                    "file_name": os.path.basename(file_path)
                }

            # 6.删除文件对象
            try:
                client.files.delete(file_id=file_object.id)
            except Exception as delete_error:
                logger.warning(f"删除月之暗面文件对象失败: {str(delete_error)}")
                # 不影响主流程，继续返回结果

            # 7.返回提取的文本内容
            if not text_content:
                return {
                    "success": False,
                    "text": "",
                    "error": "未能从文件中提取到文本内容，请确认文件格式正确且包含可识别的文本",
                    "file_name": os.path.basename(file_path)
                }

            return {
                "success": True,
                "text": text_content,
                "error": None,
                "file_name": os.path.basename(file_path)
            }

        except Exception as e:
            logger.error(f"OCR识别失败: {str(e)}", exc_info=True)
            return {
                "success": False,
                "text": "",
                "error": str(e),
                "file_name": os.path.basename(file_path)
            }
