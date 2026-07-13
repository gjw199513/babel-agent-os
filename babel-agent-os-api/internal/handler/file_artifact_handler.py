#!/usr/bin/env python
# pyright: reportArgumentType=false
# -*- coding: utf-8 -*-
from dataclasses import dataclass
from uuid import UUID

from flask import send_file
from flask_login import current_user, login_required
from injector import inject

from internal.exception import NotFoundException
from internal.service import FileArtifactService


@inject
@dataclass
class FileArtifactHandler:
    file_artifact_service: FileArtifactService

    @login_required
    def download(self, artifact_id: UUID):
        artifact = self.file_artifact_service.get_artifact(artifact_id, current_user)
        path = self.file_artifact_service.local_path(artifact)
        if not path.is_file():
            raise NotFoundException("文件记录存在，但物理文件已丢失")
        return send_file(
            path,
            as_attachment=True,
            download_name=artifact.name,
            mimetype=artifact.mime_type,
            conditional=True,
        )
