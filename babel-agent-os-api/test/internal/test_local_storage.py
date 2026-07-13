#!/usr/bin/env python
# -*- coding: utf-8 -*-
import io
import uuid
from types import SimpleNamespace
from typing import Any, cast

from flask import Flask
from werkzeug.datastructures import FileStorage

from internal.model import Account
from internal.service.storage import LocalStorageService
from internal.service.upload_file_service import UploadFileService


class FakeUploadFileService:
    def create_upload_file(self, **kwargs):
        return SimpleNamespace(id=uuid.uuid4(), **kwargs)


def test_local_storage_upload_download_and_url(tmp_path):
    app = Flask(__name__)
    app.config["BABEL_AGENT_OS_LOCAL_FILES_DIR"] = str(tmp_path / "files")
    app.add_url_rule(
        "/upload-files/local/<path:key>",
        endpoint="static_local_file",
        view_func=lambda key: key,
    )

    service = LocalStorageService(cast(UploadFileService, FakeUploadFileService()))
    account = cast(Account, SimpleNamespace(id=uuid.uuid4()))

    with app.app_context():
        upload = cast(Any, service.upload_file(
            FileStorage(stream=io.BytesIO(b"hello"), filename="hello.txt", content_type="text/plain"),
            only_image=False,
            account=account,
        ))
        target_path = tmp_path / "downloaded.txt"
        service.download_file(upload.key, str(target_path))

        assert target_path.read_bytes() == b"hello"
        assert upload.hash
        assert upload.key.endswith(".txt")
        assert service.get_file_url(upload.key).endswith(f"/upload-files/local/{upload.key}")
