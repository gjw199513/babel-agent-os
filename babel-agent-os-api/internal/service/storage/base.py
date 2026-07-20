#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/10/24 15:47
@Author  : Open Source Contributors
@File    : base.py
"""
import abc
from urllib.parse import unquote, urlparse
from typing import Optional
from werkzeug.datastructures import FileStorage

from internal.model import UploadFile, Account


class StorageService(abc.ABC):
    """抽象存储服务基类，用于定义存储服务的通用接口"""

    @abc.abstractmethod
    def upload_file(self, file: FileStorage, only_image: bool, account: Account) -> UploadFile:
        """上传文件到对象存储，上传后返回文件的信息"""
        pass

    @abc.abstractmethod
    def download_file(self, key: str, target_file_path: str) -> None:
        """下载对象存储云端的文件到本地的指定路径"""
        pass

    def put_file(self, key: str, local_file_path: str, content_type: Optional[str] = None) -> str:
        """保存本地文件到存储服务并返回可访问URL"""
        raise NotImplementedError

    def put_bytes(self, key: str, content: bytes, content_type: Optional[str] = None) -> str:
        """保存二进制内容到存储服务并返回可访问URL"""
        raise NotImplementedError

    def delete_file(self, key: str) -> None:
        """Delete an object when the owning workflow explicitly permits it."""
        raise NotImplementedError

    @classmethod
    @abc.abstractmethod
    def get_file_url(cls, key: str) -> str:
        """根据传递的云端key获取文件的实际URL地址"""
        pass

    @classmethod
    @abc.abstractmethod
    def get_client(cls) -> object:
        """获取对象存储客户端"""
        pass

    @classmethod
    @abc.abstractmethod
    def get_bucket(cls) -> str:
        """获取存储桶的名字"""
        pass

    @classmethod
    def key_from_url(cls, value: str) -> str:
        if not value or not value.startswith(("http://", "https://", "/")):
            return value
        parsed_url = urlparse(value)
        path = parsed_url.path if parsed_url.scheme else value
        marker = "/upload-files/local/"
        if marker in path:
            return unquote(path.split(marker, 1)[1])
        path_parts = path.lstrip("/").split("/", 1)
        return unquote(path_parts[1] if len(path_parts) == 2 else path_parts[0])
