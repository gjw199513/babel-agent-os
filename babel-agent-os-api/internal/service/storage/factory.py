#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/10/24 16:47
@Author  : Open Source Contributors
@File    : factory.py
"""
from enum import Enum
from dataclasses import dataclass
from flask import current_app
from injector import inject

from internal.runtime import StorageProvider
from .base import StorageService
from .cos_storage import CosService
from .local_storage import LocalStorageService
from .minio_storage import MinioService


class StorageType(Enum):
    """存储服务类型枚举"""
    COS = "cos"  # 腾讯云对象存储
    MINIO = "minio"  # MinIO对象存储
    LOCAL = "local"  # 本地文件系统


@inject
@dataclass
class StorageServiceFactory:
    """存储服务工厂，用于在代码中选择使用哪种存储服务"""
    cos_service: CosService
    minio_service: MinioService
    local_storage_service: LocalStorageService

    def get_storage_service(self, storage_type: StorageType | None = None) -> StorageService:
        """
        根据指定的存储类型获取对应的存储服务

        Args:
            storage_type: 存储类型，默认为COS

        Returns:
            对应类型的存储服务实例
        """
        if storage_type is None:
            provider = current_app.config.get("BABEL_AGENT_OS_STORAGE_PROVIDER", StorageProvider.MINIO.value)
            storage_type = StorageType(provider)
        if storage_type == StorageType.LOCAL:
            return self.local_storage_service
        if storage_type == StorageType.MINIO:
            return self.minio_service
        return self.cos_service
