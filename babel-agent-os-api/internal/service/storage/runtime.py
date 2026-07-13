#!/usr/bin/env python
# -*- coding: utf-8 -*-
from typing import cast

from flask import current_app

from internal.runtime import StorageProvider
from .base import StorageService
from .cos_storage import CosService
from .local_storage import LocalStorageService
from .minio_storage import MinioService
from ..upload_file_service import UploadFileService


def _resolve_storage_provider() -> str:
    try:
        return current_app.config.get("BABEL_AGENT_OS_STORAGE_PROVIDER", StorageProvider.MINIO.value)
    except RuntimeError:
        from config import Config

        return Config().BABEL_AGENT_OS_STORAGE_PROVIDER


def get_runtime_storage_service() -> StorageService:
    """Resolve storage service outside injector-managed classes."""
    provider = _resolve_storage_provider()

    if provider == StorageProvider.LOCAL.value:
        return LocalStorageService(cast(UploadFileService, None))
    if provider == StorageProvider.COS.value:
        return CosService(cast(UploadFileService, None))
    return MinioService(cast(UploadFileService, None))
