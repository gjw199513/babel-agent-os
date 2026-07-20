#!/usr/bin/env python
# -*- coding: utf-8 -*-
import hashlib
import io
import os
import shutil
import uuid
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from flask import current_app, url_for
from injector import inject
from werkzeug.datastructures import FileStorage
from werkzeug.security import safe_join

from internal.entity.upload_file_entity import ALLOWED_DOCUMENT_EXTENSION, ALLOWED_IMAGE_EXTENSION
from internal.exception import FailException
from internal.model import Account, UploadFile
from .base import StorageService
from ..upload_file_service import UploadFileService


@inject
@dataclass
class LocalStorageService(StorageService):
    """Local filesystem storage for local profile."""

    upload_file_service: UploadFileService

    def upload_file(self, file: FileStorage, only_image: bool, account: Account) -> UploadFile:
        filename = file.filename or "upload"
        extension = filename.rsplit(".", 1)[-1] if "." in filename else ""
        extension_lower = extension.lower()
        if extension_lower not in (ALLOWED_IMAGE_EXTENSION + ALLOWED_DOCUMENT_EXTENSION):
            raise FailException(f"该.{extension}扩展的文件不允许上传")
        if only_image and extension_lower not in ALLOWED_IMAGE_EXTENSION:
            raise FailException(f"该.{extension}扩展的文件不支持上传，请上传正确的图片")

        now = datetime.now()
        random_filename = f"{uuid.uuid4()}.{extension_lower}" if extension_lower else str(uuid.uuid4())
        # Physical storage always carries the owner in its path.  The database
        # record remains authoritative, while this layout makes local backup,
        # migration and filesystem inspection safe across multiple accounts.
        upload_key = f"accounts/{account.id}/uploads/{now.year}/{now.month:02d}/{now.day:02d}/{random_filename}"
        file_content = file.stream.read()

        target_path = self._path_for_key(upload_key)
        target_path.parent.mkdir(parents=True, exist_ok=True)
        target_path.write_bytes(file_content)

        return self.upload_file_service.create_upload_file(
            account_id=account.id,
            name=filename,
            key=upload_key,
            size=len(file_content),
            extension=extension_lower,
            mime_type=file.mimetype,
            hash=hashlib.sha3_256(file_content).hexdigest(),
        )

    def download_file(self, key: str, target_file_path: str) -> None:
        source_path = self._path_for_key(key)
        if not source_path.exists():
            raise FileNotFoundError(f"local storage file not found: {key}")
        os.makedirs(os.path.dirname(target_file_path), exist_ok=True)
        shutil.copyfile(source_path, target_file_path)

    def put_bytes(self, key: str, content: bytes, content_type: str | None = None) -> str:
        target_path = self._path_for_key(key)
        target_path.parent.mkdir(parents=True, exist_ok=True)
        target_path.write_bytes(content)
        return self.get_file_url(key)

    def put_file(self, key: str, local_file_path: str, content_type: str | None = None) -> str:
        target_path = self._path_for_key(key)
        target_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(local_file_path, target_path)
        return self.get_file_url(key)

    def delete_file(self, key: str) -> None:
        self._path_for_key(key).unlink(missing_ok=True)

    @classmethod
    def get_file_url(cls, key: str) -> str:
        try:
            return url_for("static_local_file", key=key, _external=True)
        except RuntimeError:
            return f"/upload-files/local/{key}"

    @classmethod
    def get_client(cls) -> object:
        return cls

    @classmethod
    def get_bucket(cls) -> str:
        return "local"

    @classmethod
    def _root(cls) -> Path:
        # The local-files base directory is a hidden system configuration in
        # the database.  Fall back to the process configuration only while
        # bootstrapping or in isolated unit tests where no Flask injector runs.
        try:
            from app.http.module import injector
            from internal.service.user_configuration_service import UserConfigurationService

            path = injector.get(UserConfigurationService).get_local_files_base_directory()
        except Exception:  # noqa: BLE001 - bootstrapping must remain filesystem-only
            try:
                path = current_app.config.get("BABEL_AGENT_OS_LOCAL_FILES_DIR")
            except RuntimeError:
                path = os.getenv("BABEL_AGENT_OS_LOCAL_FILES_DIR")
        if not path:
            path = os.path.abspath("./storage/local/files")
        return Path(path).expanduser().resolve()

    @classmethod
    def _path_for_key(cls, key: str) -> Path:
        root = cls._root()
        safe_path = safe_join(str(root), key)
        if safe_path is None:
            raise FailException("本地文件key不合法")
        return Path(safe_path)
