#!/usr/bin/env python
# pyright: reportCallIssue=false, reportAttributeAccessIssue=false, reportArgumentType=false, reportGeneralTypeIssues=false
# -*- coding: utf-8 -*-
"""Authenticated file artifacts backed by the configured local storage root."""

import mimetypes
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import UUID

from flask import current_app
from injector import inject

from internal.exception import ForbiddenException, NotFoundException
from internal.model import Account, FileArtifact, UploadFile
from pkg.sqlalchemy import SQLAlchemy
from .base_service import BaseService
from .storage.local_storage import LocalStorageService


@inject
@dataclass
class FileArtifactService(BaseService):
    """Creates URLs only for files with a durable account ownership record."""

    db: SQLAlchemy

    def create_or_update(
            self,
            account_id: UUID,
            storage_key: str,
            *,
            name: str,
            mime_type: str = "",
            size: int = 0,
            source_type: str = "local_file",
            source_id: UUID | None = None,
            metadata: dict[str, Any] | None = None,
    ) -> FileArtifact:
        artifact = self.db.session.query(FileArtifact).filter(
            FileArtifact.storage_key == storage_key,
        ).one_or_none()
        if artifact is not None and artifact.account_id != account_id:
            raise ForbiddenException("该文件已属于其他用户，不能覆盖")
        if artifact is None:
            artifact = FileArtifact(
                account_id=account_id,
                storage_key=storage_key,
                name=name,
                mime_type=mime_type or mimetypes.guess_type(name)[0] or "application/octet-stream",
                size=size,
                source_type=source_type,
                source_id=source_id,
                artifact_metadata=metadata or {},
            )
            with self.db.auto_commit():
                self.db.session.add(artifact)
        else:
            with self.db.auto_commit():
                artifact.name = name
                artifact.mime_type = mime_type or mimetypes.guess_type(name)[0] or "application/octet-stream"
                artifact.size = size
                artifact.source_type = source_type
                artifact.source_id = source_id
                artifact.artifact_metadata = metadata or {}
                artifact.status = "active"
        return artifact

    def get_artifact(self, artifact_id: UUID, account: Account) -> FileArtifact:
        artifact = self.db.session.query(FileArtifact).filter(
            FileArtifact.id == artifact_id,
            FileArtifact.account_id == account.id,
            FileArtifact.status == "active",
        ).one_or_none()
        if artifact is None:
            raise NotFoundException("文件不存在或无权访问")
        return artifact

    @staticmethod
    def download_url(artifact: FileArtifact) -> str:
        return f"/artifacts/{artifact.id}/download"

    @staticmethod
    def local_path(artifact: FileArtifact) -> Path:
        return LocalStorageService._path_for_key(artifact.storage_key)

    def dump_artifact(self, artifact: FileArtifact) -> dict[str, Any]:
        return {
            "id": str(artifact.id),
            "name": artifact.name,
            "mime_type": artifact.mime_type,
            "size": artifact.size,
            "source_type": artifact.source_type,
            "file_url": self.download_url(artifact),
        }

    def adopt_legacy_upload(
            self,
            account_id: UUID,
            legacy_key: str,
            *,
            storage_root: Path,
            destination_prefix: str,
    ) -> str | None:
        """Move an old date-only upload into the account directory on first use."""
        upload = self.db.session.query(UploadFile).filter(
            UploadFile.account_id == account_id,
            UploadFile.key == legacy_key,
        ).one_or_none()
        if upload is None:
            return None
        source = (storage_root / legacy_key).resolve()
        root = storage_root.resolve()
        if root not in source.parents or not source.is_file():
            return None
        target_key = f"{destination_prefix.rstrip('/')}/uploads/legacy/{upload.id}-{Path(str(upload.name)).name}"
        target = (root / target_key).resolve()
        if root not in target.parents:
            return None
        target.parent.mkdir(parents=True, exist_ok=True)
        if source != target:
            shutil.move(str(source), str(target))
        with self.db.auto_commit():
            upload.key = target_key
        return target_key
