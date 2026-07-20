#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""对话服务 Skill 副本、绑定和运行时渐进加载。"""

from __future__ import annotations

import base64
import hashlib
import os
import shutil
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any, Iterable
from uuid import UUID

from flask import current_app
from injector import inject
from langchain_core.tools import StructuredTool
from werkzeug.datastructures import FileStorage
from werkzeug.security import safe_join

from internal.entity.chat_service_entity import ChatServiceStatus
from internal.exception import ForbiddenException, NotFoundException, ValidateErrorException
from internal.lib.id_generator import uuid7
from internal.model import Account, ChatService, ChatServiceConfigVersion, ChatServiceSkill, Skill
from pkg.sqlalchemy import SQLAlchemy
from .base_service import BaseService
from .skill_service import SkillService, extract_uploaded_files, _record_bytes, _hashes, parse_markdown_frontmatter, _decode_text


def _root() -> Path:
    configured = current_app.config.get("BABEL_AGENT_OS_LOCAL_FILES_DIR") or os.getenv(
        "BABEL_AGENT_OS_LOCAL_FILES_DIR", "./storage/local/files"
    )
    return Path(configured).expanduser().resolve()


def _safe_storage_path(key: str) -> Path:
    result = safe_join(str(_root()), key)
    if result is None:
        raise ValidateErrorException("Skill 工作区路径不合法")
    return Path(result)


def _service_prefix(chat_service_id: UUID) -> str:
    return f"chat-services/{chat_service_id}/skills"


def _copy_files(prefix: str, files: list[dict[str, Any]]) -> str:
    root = _safe_storage_path(prefix)
    root.parent.mkdir(parents=True, exist_ok=True)
    staging = root.parent / f".{root.name}.staging-{uuid7()}"
    staging.mkdir(parents=True, exist_ok=False)
    try:
        for item in files:
            path = PurePosixPath(str(item.get("path", "")))
            if not path or path.is_absolute() or ".." in path.parts:
                raise ValidateErrorException("Skill 文件路径不合法")
            target = staging.joinpath(*path.parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(_record_bytes(item))
        if root.exists():
            if root.is_symlink() or not root.is_dir():
                raise ValidateErrorException("Skill 工作区路径不是安全目录")
            shutil.rmtree(root)
        staging.rename(root)
    except Exception:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    return hashlib.sha256(
        b"".join(
            str(item["path"]).encode() + b"\0" + _record_bytes(item) + b"\0"
            for item in sorted(files, key=lambda value: value["path"])
        )
    ).hexdigest()


def _read_files(prefix: str) -> list[dict[str, Any]]:
    root = _safe_storage_path(prefix)
    if not root.is_dir():
        raise NotFoundException("对话服务 Skill 工作区不存在")
    files: list[dict[str, Any]] = []
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise ValidateErrorException("Skill 工作区不允许包含符号链接")
        if path.is_file():
            content = path.read_bytes()
            files.append({
                "path": path.relative_to(root).as_posix(),
                "content": base64.b64encode(content).decode("ascii"),
                "encoding": "base64",
                "size": len(content),
                "sha256": hashlib.sha256(content).hexdigest(),
            })
    if not any(item["path"] == "SKILL.md" for item in files):
        raise ValidateErrorException("Skill 工作区必须包含 SKILL.md")
    return files


@inject
@dataclass
class ChatServiceSkillService(BaseService):
    db: SQLAlchemy
    skill_service: SkillService

    def _chat_service(self, chat_service_id: UUID, account: Account) -> ChatService:
        row = self.get(ChatService, chat_service_id)
        if not row:
            raise NotFoundException("对话服务不存在")
        if row.account_id != account.id:
            raise ForbiddenException("无权访问该对话服务")
        return row

    def _binding(self, chat_service_id: UUID, binding_id: UUID, account: Account) -> ChatServiceSkill:
        self._chat_service(chat_service_id, account)
        row = self.get(ChatServiceSkill, binding_id)
        if not row or row.chat_service_id != chat_service_id:
            raise NotFoundException("对话服务 Skill 不存在")
        return row

    def _demote_if_published(self, app: ChatService) -> None:
        if app.status == ChatServiceStatus.PUBLISHED:
            self.update(app, status=ChatServiceStatus.DRAFT, chat_service_config_id=None)

    def list(self, chat_service_id: UUID, account: Account) -> list[ChatServiceSkill]:
        self._chat_service(chat_service_id, account)
        rows = self.db.session.query(ChatServiceSkill).filter(
            ChatServiceSkill.chat_service_id == chat_service_id
        ).order_by(ChatServiceSkill.created_at.asc()).all()
        for row in rows:
            self._refresh_source_status(row)
        return rows

    def _refresh_source_status(self, row: ChatServiceSkill) -> None:
        if row.source_type != "asset" or not row.source_asset_id:
            row.source_status = "local_only"
            return
        asset = self.db.session.query(Skill).filter(Skill.id == row.source_asset_id).one_or_none()
        if asset is None or asset.status == "archived":
            row.source_status = "source_deleted"
            return
        try:
            current = self.skill_service.get_detail(asset.id, self._account_for_asset(asset))
            current_hash = current.working_tree_package_hash or current.package_hash
        except Exception:
            current_hash = asset.working_tree_package_hash or asset.package_hash
        row.source_status = "synced" if current_hash == row.source_package_hash else "update_available"

    def _account_for_asset(self, asset: Skill) -> Account:
        account = self.db.session.query(Account).filter(Account.id == asset.account_id).one_or_none()
        if account is None:
            raise NotFoundException("Skill 所属账号不存在")
        return account

    def _create_binding(
        self,
        app: ChatService,
        files: list[dict[str, Any]],
        *,
        source_type: str,
        source_asset: Skill | None = None,
        display_name: str = "",
        original_name: str = "",
        description: str = "",
        static_scan_report: dict[str, Any] | None = None,
    ) -> ChatServiceSkill:
        _, package_hash = _hashes(files)
        binding = ChatServiceSkill(
            id=uuid7(),
            chat_service_id=app.id,
            source_type=source_type,
            source_asset_id=source_asset.id if source_asset else None,
            source_asset_name=source_asset.display_name if source_asset else "",
            original_name=(source_asset.original_name if source_asset else (original_name or display_name)),
            display_name=display_name or (source_asset.display_name if source_asset else (original_name or "未命名 Skill")),
            description=source_asset.description if source_asset else description,
            storage_prefix=f"{_service_prefix(app.id)}/{uuid7()}",
            source_package_hash=(source_asset.working_tree_package_hash or source_asset.package_hash) if source_asset else "",
            local_package_hash=package_hash,
            source_status="synced" if source_asset else "local_only",
            static_scan_report=static_scan_report or {},
        )
        # 目录名必须和绑定 ID 一致，便于复制、删除和审计。
        binding.storage_prefix = f"{_service_prefix(app.id)}/{binding.id}"
        _copy_files(binding.storage_prefix, files)
        self.db.session.add(binding)
        return binding

    def add_from_asset(self, chat_service_id: UUID, skill_id: UUID, account: Account) -> ChatServiceSkill:
        app = self._chat_service(chat_service_id, account)
        asset = self.skill_service.get_detail(skill_id, account)
        if asset.status == "archived":
            raise ValidateErrorException("归档 Skill 不能添加")
        if self.db.session.query(ChatServiceSkill).filter_by(chat_service_id=app.id, source_asset_id=asset.id).first():
            raise ValidateErrorException("该 Skill 已添加到对话服务")
        self._demote_if_published(app)
        with self.db.auto_commit():
            return self._create_binding(app, asset.current_files, source_type="asset", source_asset=asset)

    def add_upload(
        self,
        chat_service_id: UUID,
        file: FileStorage,
        extras: Iterable[FileStorage],
        account: Account,
        *,
        display_name: str = "",
        save_to_assets: bool = False,
    ) -> ChatServiceSkill:
        app = self._chat_service(chat_service_id, account)
        files = extract_uploaded_files(file, extras)
        skill_md = next(item for item in files if item["path"] == "SKILL.md")
        original_name, description = parse_markdown_frontmatter(_decode_text(_record_bytes(skill_md)))
        source_asset = None
        if save_to_assets:
            # 资产保存和服务副本是两个物理目录；资产服务完成同等级扫描。
            primary = FileStorage(stream=__import__("io").BytesIO(_record_bytes(files[0])), filename=files[0]["path"])
            extra = [FileStorage(stream=__import__("io").BytesIO(_record_bytes(item)), filename=item["path"]) for item in files[1:]]
            source_asset = self.skill_service.create_from_upload(primary, extra, display_name, False, "zh-CN", account)
            files = source_asset.current_files
        self._demote_if_published(app)
        with self.db.auto_commit():
            return self._create_binding(
                app,
                files,
                source_type="asset" if source_asset else "local",
                source_asset=source_asset,
                display_name=display_name,
                original_name=original_name,
                description=description,
                static_scan_report=(source_asset.static_scan_report if source_asset else {}),
            )

    def remove(self, chat_service_id: UUID, binding_id: UUID, account: Account) -> None:
        app = self._chat_service(chat_service_id, account)
        binding = self._binding(chat_service_id, binding_id, account)
        self._demote_if_published(app)
        with self.db.auto_commit():
            root = _safe_storage_path(binding.storage_prefix)
            if root.exists():
                if root.is_symlink() or not root.is_dir():
                    raise ValidateErrorException("Skill 工作区路径不是安全目录")
                shutil.rmtree(root)
            self.db.session.delete(binding)

    def sync(self, chat_service_id: UUID, binding_id: UUID, account: Account) -> ChatServiceSkill:
        app = self._chat_service(chat_service_id, account)
        binding = self._binding(chat_service_id, binding_id, account)
        if binding.source_type != "asset" or not binding.source_asset_id:
            raise ValidateErrorException("本地上传 Skill 没有可同步来源")
        asset = self.skill_service.get_detail(binding.source_asset_id, account)
        self._demote_if_published(app)
        with self.db.auto_commit():
            package_hash = _copy_files(binding.storage_prefix, asset.current_files)
            binding.source_package_hash = asset.working_tree_package_hash or asset.package_hash
            binding.local_package_hash = package_hash
            binding.source_status = "synced"
            binding.updated_at = __import__("datetime").datetime.now()
        return binding

    def runtime_context(
        self,
        chat_service_id: UUID,
        mode: str,
        explicit_ids: list[str] | None = None,
        *,
        require_published: bool = False,
    ) -> tuple[str, list[StructuredTool]]:
        rows = self.db.session.query(ChatServiceSkill).filter(
            ChatServiceSkill.chat_service_id == chat_service_id,
            ChatServiceSkill.enabled == 1,
        ).all()
        app = self.db.session.query(ChatService).filter(ChatService.id == chat_service_id).one_or_none()
        for row in rows:
            try:
                _, local_hash = _hashes(_read_files(row.storage_prefix))
            except Exception as exc:
                if require_published and app and app.status == ChatServiceStatus.PUBLISHED:
                    self.update(app, status=ChatServiceStatus.DRAFT, chat_service_config_id=None)
                    raise ValidateErrorException("对话服务 Skill 工作区不可用，服务已下线，请修复后重新发布") from exc
                continue
            if local_hash != row.local_package_hash:
                if require_published and app and app.status == ChatServiceStatus.PUBLISHED:
                    self.update(app, status=ChatServiceStatus.DRAFT, chat_service_config_id=None)
                    raise ValidateErrorException("对话服务 Skill 已被修改，服务已下线，请确认后重新发布")
                row.local_package_hash = local_hash
        allowed = {str(item) for item in (explicit_ids or [])}
        if mode == "explicit":
            rows = [row for row in rows if str(row.id) in allowed]
        if not rows:
            return "", []
        index = "\n".join(
            f"- id={row.id}; name={row.display_name or row.original_name}; description={row.description}; "
            "完整说明请调用 read_skill_file 读取 SKILL.md"
            for row in rows
        )
        row_map = {str(row.id): row for row in rows}

        def read_skill_file(skill_id: str, path: str = "SKILL.md") -> str:
            row = row_map.get(str(skill_id))
            if row is None:
                raise ValueError("Skill 不在当前对话服务可用范围内")
            relative = PurePosixPath(path)
            if relative.is_absolute() or ".." in relative.parts:
                raise ValueError("Skill 文件路径不合法")
            target = _safe_storage_path(row.storage_prefix).joinpath(*relative.parts)
            root = _safe_storage_path(row.storage_prefix).resolve()
            resolved = target.resolve()
            if root != resolved and root not in resolved.parents:
                raise ValueError("Skill 文件路径越界")
            if not resolved.is_file():
                raise ValueError("Skill 文件不存在")
            return resolved.read_text(encoding="utf-8")

        tool = StructuredTool.from_function(
            func=read_skill_file,
            name="read_skill_file",
            description="按需读取当前对话服务已绑定 Skill 的 SKILL.md 或其引用文件。先读取 SKILL.md，再按其中指引读取其他文件。",
        )
        protocol = (
            "<Skill 使用协议>\n"
            "1. 当用户任务匹配某个 Skill 时，第一步必须调用 read_skill_file 读取该 Skill 的 SKILL.md；"
            "不能只凭索引摘要猜测步骤。\n"
            "2. 读取后必须遵循 SKILL.md 的执行步骤，并按其中要求调用当前服务已挂载的原子工具；"
            "Skill 本身是工作流说明书，不是可直接执行的脚本。\n"
            "3. 如果任务不匹配任何 Skill，不要为了展示而调用 Skill。\n"
            "</Skill 使用协议>"
        )
        return f"{protocol}\n\n<当前服务可用 Skill 索引>\n{index}\n</当前服务可用 Skill 索引>", [tool]

    def delete_chat_service_workspace(self, chat_service_id: UUID) -> None:
        root = _safe_storage_path(_service_prefix(chat_service_id))
        if root.exists() and root.is_dir() and not root.is_symlink():
            shutil.rmtree(root)

    def clone_workspace(self, source_chat_service_id: UUID, target_chat_service_id: UUID) -> None:
        """复制服务当前全部 Skill 目录和绑定元数据，不共享物理目录。"""
        rows = self.db.session.query(ChatServiceSkill).filter(
            ChatServiceSkill.chat_service_id == source_chat_service_id
        ).all()
        for source in rows:
            files = _read_files(source.storage_prefix)
            target = ChatServiceSkill(
                id=uuid7(),
                chat_service_id=target_chat_service_id,
                source_type=source.source_type,
                source_asset_id=source.source_asset_id,
                source_asset_name=source.source_asset_name,
                original_name=source.original_name,
                display_name=source.display_name,
                description=source.description,
                storage_prefix=f"{_service_prefix(target_chat_service_id)}/{uuid7()}",
                source_package_hash=source.source_package_hash,
                local_package_hash=source.local_package_hash,
                source_status=source.source_status,
                enabled=source.enabled,
                static_scan_report=source.static_scan_report or {},
            )
            target.storage_prefix = f"{_service_prefix(target_chat_service_id)}/{target.id}"
            _copy_files(target.storage_prefix, files)
            self.db.session.add(target)
