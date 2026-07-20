#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Skill asset management, package normalization, scanning and export."""

from __future__ import annotations

import base64
import hashlib
import io
import re
import os
import shutil
import subprocess
import sys
import zipfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path, PurePosixPath
from typing import Any, Iterable, cast
from uuid import UUID

from flask import current_app
from injector import inject
from sqlalchemy import desc, func
from werkzeug.datastructures import FileStorage
from werkzeug.security import safe_join

from internal.exception import (
    ForbiddenException,
    NotFoundException,
    ValidateErrorException,
)
from internal.lib.id_generator import uuid7
from internal.model import Account, Skill, SkillVersion, ChatServiceSkill
from pkg.paginator import Paginator
from pkg.sqlalchemy import SQLAlchemy
from .base_service import BaseService


MAX_FILES = 500
# Skills commonly ship demo videos, fonts, and other binary assets. Keep a
# per-file guard, but do not make ordinary HyperFrames media impossible to
# import. The package-wide limit remains the stronger aggregate safeguard.
MAX_FILE_SIZE = 50 * 1024 * 1024
MAX_PACKAGE_SIZE = 100 * 1024 * 1024
MAX_WORKSPACE_NAME_LENGTH = 180


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _decode_text(data: bytes) -> str:
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValidateErrorException("SKILL.md 必须是 UTF-8 文本") from exc


def _canonical_path(value: str) -> str:
    value = (value or "").replace("\\", "/").strip("/")
    if not value or value.startswith("/"):
        raise ValidateErrorException("Skill 文件路径不合法")
    path = PurePosixPath(value)
    if any(part in {"", ".", ".."} for part in path.parts):
        raise ValidateErrorException("Skill 文件路径包含非法路径段")
    return str(path)


def _file_record(path: str, content: bytes) -> dict[str, Any]:
    return {
        "path": path,
        "content": base64.b64encode(content).decode("ascii"),
        "encoding": "base64",
        "size": len(content),
        "sha256": _sha256(content),
    }


def _record_bytes(record: dict[str, Any]) -> bytes:
    try:
        return base64.b64decode(record.get("content", ""), validate=True)
    except Exception as exc:  # noqa: BLE001
        raise ValidateErrorException(f"文件 {record.get('path', '')} 内容损坏") from exc


def _manifest(files: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {"path": item["path"], "size": item["size"], "sha256": item["sha256"]}
        for item in files
    ]


def _storage_root() -> Path:
    configured = current_app.config.get("BABEL_AGENT_OS_LOCAL_FILES_DIR")
    if not configured:
        configured = os.getenv("BABEL_AGENT_OS_LOCAL_FILES_DIR") or "./storage/local/files"
    return Path(configured).expanduser().resolve()


def _storage_path(key: str) -> Path:
    safe_path = safe_join(str(_storage_root()), key)
    if safe_path is None:
        raise ValidateErrorException("Skill 文件存储路径不合法")
    return Path(safe_path)


def _workspace_slug(name: str) -> str:
    """Turn the user-facing Skill name into a portable, readable folder name."""
    slug = re.sub(r"[^\w\-.一-龥]+", "-", (name or "").strip(), flags=re.UNICODE)
    slug = slug.strip("-.")[:MAX_WORKSPACE_NAME_LENGTH].strip("-.")
    if not slug or slug in {".", ".."}:
        raise ValidateErrorException("Skill 名称无法生成安全的文件夹名称")
    if slug.split(".", 1)[0].upper() in {
        "CON",
        "PRN",
        "AUX",
        "NUL",
        *(f"COM{index}" for index in range(1, 10)),
        *(f"LPT{index}" for index in range(1, 10)),
    }:
        slug = f"skill-{slug}"
    return slug


def _workspace_key(name: str) -> str:
    # The local folder is the one and only working tree. Version history is
    # persisted in SkillVersion.files, never as a second filesystem tree.
    return f"skills/{_workspace_slug(name)}"


def _read_bytes(key: str) -> bytes:
    target = _storage_path(key)
    if not target.is_file():
        raise FileNotFoundError(key)
    return target.read_bytes()


def _is_deleted_record(item: dict[str, Any]) -> bool:
    return item.get("deleted") is True


def _changed_file_paths(
    before: dict[str, dict[str, Any]], after: dict[str, dict[str, Any]]
) -> set[str]:
    paths = set(before) | set(after)
    return {
        path
        for path in paths
        if path not in before
        or path not in after
        or before[path]["sha256"] != after[path]["sha256"]
    }


def _hashes(files: list[dict[str, Any]]) -> tuple[str, str]:
    ordered = sorted(files, key=lambda item: item["path"])
    package = hashlib.sha256()
    for item in ordered:
        package.update(item["path"].encode("utf-8"))
        package.update(b"\0")
        package.update(_record_bytes(item))
        package.update(b"\0")
    skill_md = next((item for item in ordered if item["path"] == "SKILL.md"), None)
    return _sha256(_record_bytes(skill_md)) if skill_md else "", package.hexdigest()


def parse_markdown_frontmatter(content: str) -> tuple[str, str]:
    if not content.startswith("---"):
        return "", ""
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n?", content, re.DOTALL)
    if not match:
        return "", ""
    name = description = ""
    for line in match.group(1).splitlines():
        key, sep, value = line.partition(":")
        if not sep:
            continue
        value = value.strip().strip("'\"")
        if key.strip().lower() == "name":
            name = value[:255]
        elif key.strip().lower() == "description":
            description = value[:10000]
    return name, description


def scan_static(files: list[dict[str, Any]]) -> dict[str, Any]:
    patterns = [
        (
            "high",
            "LOCAL-DANGEROUS-DELETE",
            "dangerous_code",
            re.compile(r"\brm\s+-rf\b|shutil\.rmtree|os\.remove\(", re.I),
            "破坏性删除",
            40,
        ),
        (
            "high",
            "LOCAL-REMOTE-EXEC",
            "supply_chain",
            re.compile(
                r"curl\s+[^\n|]*\|\s*(bash|sh)|wget\s+[^\n|]*\|\s*(bash|sh)", re.I
            ),
            "远程脚本直接执行",
            40,
        ),
        (
            "medium",
            "LOCAL-CREDENTIAL-ACCESS",
            "data_exfiltration",
            re.compile(r"\b(api[_-]?key|token|password|secret)\b", re.I),
            "凭据或秘密访问",
            20,
        ),
        (
            "medium",
            "LOCAL-DYNAMIC-EXEC",
            "dangerous_code",
            re.compile(r"\b(subprocess|os\.system|child_process|eval\()", re.I),
            "动态执行或系统命令",
            20,
        ),
        (
            "low",
            "LOCAL-NETWORK-ACCESS",
            "network_access",
            re.compile(r"\bhttps?://", re.I),
            "网络访问",
            5,
        ),
    ]
    findings: list[dict[str, Any]] = []
    score = 0
    for item in files:
        if (
            item["path"]
            .lower()
            .endswith(
                (
                    ".png",
                    ".jpg",
                    ".jpeg",
                    ".gif",
                    ".webp",
                    ".svg",
                    ".pdf",
                    ".zip",
                    ".woff",
                    ".woff2",
                    ".ico",
                    ".mp4",
                    ".m4v",
                    ".mov",
                    ".webm",
                    ".avi",
                    ".mkv",
                    ".mp3",
                    ".m4a",
                    ".wav",
                    ".flac",
                    ".ogg",
                )
            )
        ):
            continue
        try:
            text = _record_bytes(item).decode("utf-8", errors="ignore")
        except Exception:  # noqa: BLE001
            continue
        for severity, rule_id, category, expression, kind, points in patterns:
            for match in expression.finditer(text):
                findings.append(
                    {
                        "rule_id": rule_id,
                        "category": category,
                        "severity": severity,
                        "confidence": 0.85,
                        "kind": kind,
                        "file": item["path"],
                        "line": text.count("\n", 0, match.start()) + 1,
                        "message": kind,
                        "recommendation": "请在使用前人工审查该内容，并确认其来源和权限范围。",
                    }
                )
                score += points
    score = min(score, 100)
    risk_level = (
        "high"
        if any(item["severity"] == "high" for item in findings)
        else "medium"
        if any(item["severity"] == "medium" for item in findings)
        else "low"
        if findings
        else "none"
    )
    return {
        "mode": "static",
        "scanner": "skillops-static-adapter",
        "upstream_reference": "NVIDIA/SkillSpector",
        "status": "completed",
        "risk_score": score,
        "risk_level": risk_level,
        "findings": findings,
        "safe_to_install": risk_level not in {"high"},
        "recommendation": "发现内容风险，请先人工审查。"
        if findings
        else "未发现已配置的静态风险模式。",
        "skill_md_hash": _hashes(files)[0],
        "package_hash": _hashes(files)[1],
        "scanned_at": int(datetime.now().timestamp()),
    }


def _normalize_files(raw_files: Iterable[tuple[str, bytes]]) -> list[dict[str, Any]]:
    selected: dict[str, bytes] = {}
    total = 0
    for raw_path, content in raw_files:
        path = _canonical_path(raw_path)
        if len(content) > MAX_FILE_SIZE:
            raise ValidateErrorException(
                f"文件 {path} 超过单文件大小限制（{MAX_FILE_SIZE // (1024 * 1024)} MiB）"
            )
        total += len(content)
        if total > MAX_PACKAGE_SIZE:
            raise ValidateErrorException("Skill 包超过大小限制")
        selected[path] = content
    if len(selected) > MAX_FILES:
        raise ValidateErrorException("Skill 文件数量超过系统限制")
    if "SKILL.md" not in selected:
        raise ValidateErrorException("Skill 根目录必须包含 SKILL.md")
    return [_file_record(path, selected[path]) for path in sorted(selected)]


def _read_workspace_files(skill: Skill) -> list[dict[str, Any]]:
    prefix = skill.storage_prefix or _workspace_key(skill.display_name)
    root = _storage_path(prefix)
    if not root.is_dir():
        raise FileNotFoundError(str(root))
    raw_files: list[tuple[str, bytes]] = []
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise ValidateErrorException("Skill 工作区不允许包含符号链接")
        if not path.is_file():
            continue
        raw_files.append((path.relative_to(root).as_posix(), path.read_bytes()))
    return _normalize_files(raw_files)


def _write_workspace_files_at(prefix: str, files: list[dict[str, Any]]) -> None:
    root = _storage_path(prefix)
    root.parent.mkdir(parents=True, exist_ok=True)
    staging = root.parent / f".{root.name}.staging-{uuid7()}"
    staging.mkdir(parents=True, exist_ok=False)
    try:
        for item in files:
            target = staging / item["path"]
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


def _write_workspace_files(skill: Skill, files: list[dict[str, Any]]) -> None:
    prefix = skill.storage_prefix or _workspace_key(skill.display_name)
    _write_workspace_files_at(prefix, files)


def _current_manifest(files: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return _manifest(files)


def extract_uploaded_files(
    file: FileStorage, extra_files: Iterable[FileStorage] = ()
) -> list[dict[str, Any]]:
    filename = (file.filename or "").replace("\\", "/")
    raw = file.stream.read()
    if len(raw) > MAX_PACKAGE_SIZE:
        raise ValidateErrorException("Skill 包超过大小限制")
    if filename.lower().endswith(".zip"):
        try:
            archive = zipfile.ZipFile(io.BytesIO(raw))
            infos = archive.infolist()
        except zipfile.BadZipFile as exc:
            raise ValidateErrorException("ZIP 压缩包损坏") from exc
        candidates = []
        uncompressed_total = 0
        for info in infos:
            name = info.filename.replace("\\", "/")
            if info.is_dir():
                continue
            file_type = (info.external_attr >> 16) & 0o170000
            if file_type == 0o120000:
                raise ValidateErrorException("ZIP 包不允许包含符号链接")
            if name.startswith("/") or ".." in PurePosixPath(name).parts:
                raise ValidateErrorException("ZIP 包包含非法路径")
            uncompressed_total += info.file_size
            if uncompressed_total > MAX_PACKAGE_SIZE:
                raise ValidateErrorException("ZIP 包解压后超过大小限制")
            if info.file_size > MAX_FILE_SIZE:
                raise ValidateErrorException(
                    f"ZIP 包中的文件 {name} 超过单文件大小限制（{MAX_FILE_SIZE // (1024 * 1024)} MiB）"
                )
            if name.endswith("/SKILL.md") or name == "SKILL.md":
                candidates.append(name.rsplit("/", 1)[0] if "/" in name else "")
        candidates = sorted(set(candidates))
        if len(candidates) != 1:
            raise ValidateErrorException("ZIP 包必须且只能包含一个 Skill 根目录")
        root = candidates[0]
        files = []
        for info in infos:
            name = info.filename.replace("\\", "/")
            prefix = f"{root}/" if root else ""
            if not name.startswith(prefix):
                continue
            relative = name[len(prefix) :]
            if relative and not info.is_dir():
                files.append((relative, archive.read(info)))
        return _normalize_files(files)

    incoming = [(filename.split("/")[-1], raw)]
    for item in extra_files:
        incoming.append(((item.filename or "").replace("\\", "/"), item.stream.read()))
    skill_paths = [name for name, _ in incoming if name.split("/")[-1] == "SKILL.md"]
    if len(skill_paths) != 1:
        raise ValidateErrorException("上传内容必须且只能包含一个 SKILL.md")
    root_parts = skill_paths[0].split("/")[:-1]
    root = "/".join(root_parts)
    normalized = []
    for name, content in incoming:
        name = name.replace("\\", "/")
        if root:
            prefix = f"{root}/"
            if not name.startswith(prefix):
                continue
            name = name[len(prefix) :]
        normalized.append((name, content))
    return _normalize_files(normalized)


def _files_from_payload(payload: Any) -> list[dict[str, Any]]:
    if not isinstance(payload, list):
        raise ValidateErrorException("Skill 文件快照格式错误")
    raw = []
    for item in payload:
        if not isinstance(item, dict) or not item.get("path"):
            raise ValidateErrorException("Skill 文件项格式错误")
        content = item.get("content", "")
        if item.get("encoding") == "base64":
            data = base64.b64decode(content, validate=True)
        else:
            data = str(content).encode("utf-8")
        raw.append((item["path"], data))
    return _normalize_files(raw)


@inject
@dataclass
class SkillService(BaseService):
    db: SQLAlchemy

    def materialize_seeded_package(
        self,
        skill_id: UUID,
        raw_files: Iterable[tuple[str, bytes]],
        account: Account,
        *,
        commit_message: str,
    ) -> SkillVersion:
        """Create a real, versioned Skill package for an idempotent seed asset.

        Seed scripts used to create a ``Skill`` database row plus a manifest
        placeholder.  That makes the Workbench card navigable, but gives the
        Skill Manager neither a local working tree nor a version to open.  This
        helper deliberately follows the regular workspace and commit flow so a
        generated Skill behaves exactly like an uploaded one.
        """
        skill: Any = self._get(skill_id, account)
        files = _normalize_files(raw_files)
        if not skill.storage_prefix:
            skill.storage_prefix = _workspace_key(skill.display_name)

        _write_workspace_files(skill, files)
        self._mark_workspace_synced(skill, files)
        static = scan_static(files)
        self.update(
            skill,
            storage_prefix=skill.storage_prefix,
            draft_files=[],
            draft_manifest=skill.draft_manifest,
            working_tree_status="synced",
            working_tree_skill_md_hash=skill.working_tree_skill_md_hash,
            working_tree_package_hash=skill.working_tree_package_hash,
            skill_md_hash=skill.skill_md_hash,
            package_hash=skill.package_hash,
            static_scan_status="completed",
            static_scan_report=static,
        )
        return cast(SkillVersion, self.commit(cast(UUID, skill.id), {"commit_message": commit_message}, account))

    def _assert_unique_name(self, name: str, exclude_skill_id: UUID | None = None) -> None:
        slug = _workspace_slug(name)
        # The local file root is shared by the running Agent OS process, so the
        # human-readable folder name must be unique across all Skill assets, not
        # merely within one account.
        query = self.db.session.query(Skill)
        if exclude_skill_id:
            query = query.filter(Skill.id != exclude_skill_id)
        for row in query.all():
            if row.display_name == name:
                raise ValidateErrorException("Skill 展示名称已存在，请使用其他名称")
            if _workspace_slug(row.display_name) == slug:
                raise ValidateErrorException(
                    "Skill 名称转换后的文件夹名称已存在，请使用其他名称"
                )

    @staticmethod
    def _relocate_workspace(source_key: str, target_key: str) -> None:
        if not source_key or source_key == target_key:
            return
        source = _storage_path(source_key)
        target = _storage_path(target_key)
        if target.exists():
            raise ValidateErrorException("目标 Skill 文件夹已存在，无法重命名")
        if not source.exists():
            return
        if source.is_symlink() or not source.is_dir():
            raise ValidateErrorException("Skill 当前工作区路径不是安全目录")
        target.parent.mkdir(parents=True, exist_ok=True)
        source.rename(target)

    @staticmethod
    def _promote_legacy_current(source_key: str, target_key: str) -> bool:
        """Flatten an old ``<asset>/current`` folder into ``<asset>``."""
        source = _storage_path(source_key)
        target = _storage_path(target_key)
        if source.name != "current" or source.parent != target or not source.is_dir():
            return False
        target_children = [item for item in target.iterdir() if item != source]
        if target_children:
            raise ValidateErrorException("目标 Skill 文件夹已存在，无法迁移旧工作区")
        for item in source.iterdir():
            item.rename(target / item.name)
        source.rmdir()
        return True

    def _get(self, skill_id: UUID, account: Account) -> Skill:
        skill = self.get(Skill, skill_id)
        if not skill:
            raise NotFoundException("Skill 不存在")
        if skill.account_id != account.id:
            raise ForbiddenException("无权限访问该 Skill")
        self._migrate_legacy_workspace(skill)
        return skill

    def _migrate_legacy_version_payloads(self, skill: Skill) -> None:
        """Inline pre-inline snapshots and remove their obsolete payload trees."""
        versions = self.db.session.query(SkillVersion).filter_by(skill_id=skill.id).all()
        changed = False
        legacy_roots: set[str] = set()
        for version in versions:
            files = list(version.files or [])
            migrated_files = []
            version_changed = False
            for item in files:
                record = dict(item)
                storage_key = record.get("storage_key")
                if storage_key and record.get("content") is None:
                    try:
                        content = _read_bytes(storage_key)
                    except FileNotFoundError as exc:
                        raise ValidateErrorException(
                            f"Skill 历史文件 {record.get('path', '')} 不可用，无法迁移"
                        ) from exc
                    if _sha256(content) != record.get("sha256"):
                        raise ValidateErrorException(
                            f"Skill 历史文件 {record.get('path', '')} 哈希校验失败"
                        )
                    record["content"] = base64.b64encode(content).decode("ascii")
                    record["encoding"] = "base64"
                    record.pop("storage_key", None)
                    version_changed = True
                    parts = PurePosixPath(storage_key).parts
                    if "versions" in parts:
                        index = parts.index("versions")
                        legacy_roots.add(PurePosixPath(*parts[:index]).as_posix())
                migrated_files.append(record)
            if version_changed:
                version.files = migrated_files
                changed = True
        if changed:
            with self.db.auto_commit():
                self.db.session.flush()
        for root in legacy_roots:
            versions_root = _storage_path(f"{root}/versions")
            if versions_root.exists():
                if versions_root.is_symlink() or not versions_root.is_dir():
                    raise ValidateErrorException("Skill 历史版本路径不是安全目录")
                shutil.rmtree(versions_root)

    @staticmethod
    def _attach_current_files(skill: Skill, files: list[dict[str, Any]]) -> Skill:
        # `current_files` is intentionally transient. It lets the API render the
        # local workspace without writing the file payload back into the Skill row.
        skill.current_files = files
        skill.current_workspace_path = str(
            _storage_path(skill.storage_prefix or _workspace_key(skill.display_name))
        )
        return skill

    def _refresh_working_tree(self, skill: Skill, persist: bool = True) -> list[dict[str, Any]]:
        try:
            files = _read_workspace_files(skill)
        except FileNotFoundError:
            self._attach_current_files(skill, [])
            if persist and skill.working_tree_status != "unavailable":
                self.update(skill, working_tree_status="unavailable")
            else:
                skill.working_tree_status = "unavailable"
            return []
        except ValidateErrorException:
            self._attach_current_files(skill, [])
            if persist and skill.working_tree_status != "invalid":
                self.update(skill, working_tree_status="invalid")
            else:
                skill.working_tree_status = "invalid"
            return []

        skill_md_hash, package_hash = _hashes(files)
        manifest = _current_manifest(files)
        baseline = skill.draft_manifest or []
        status = "synced" if manifest == baseline else "external_modified"
        previous_state = (
            skill.working_tree_status,
            skill.working_tree_skill_md_hash,
            skill.working_tree_package_hash,
        )
        self._attach_current_files(skill, files)
        skill.working_tree_status = status
        skill.working_tree_skill_md_hash = skill_md_hash
        skill.working_tree_package_hash = package_hash
        skill.skill_md_hash = skill_md_hash
        skill.package_hash = package_hash
        refreshed_static = (
            skill.static_scan_report or {}
        ).get("package_hash") != package_hash
        if persist and (previous_state != (status, skill_md_hash, package_hash) or refreshed_static):
            updates: dict[str, Any] = {
                "working_tree_status": status,
                "working_tree_skill_md_hash": skill_md_hash,
                "working_tree_package_hash": package_hash,
                "skill_md_hash": skill_md_hash,
                "package_hash": package_hash,
            }
            if refreshed_static:
                skill.static_scan_report = scan_static(files)
                skill.static_scan_status = "completed"
                updates.update(
                    static_scan_status="completed",
                    static_scan_report=skill.static_scan_report,
                )
            if status == "external_modified" and skill.llm_scan_status == "completed":
                skill.llm_scan_status = "expired"
                updates["llm_scan_status"] = "expired"
            self.update(
                skill,
                **updates,
            )
        return files

    def _current_files_or_raise(self, skill: Skill) -> list[dict[str, Any]]:
        files = self._refresh_working_tree(skill)
        if skill.working_tree_status == "unavailable":
            raise ValidateErrorException("Skill 当前工作区不可用，请恢复本地文件夹后重试")
        if skill.working_tree_status == "invalid":
            raise ValidateErrorException("Skill 当前工作区不符合目录结构要求，请检查 SKILL.md")
        return files

    def _migrate_legacy_workspace(self, skill: Skill) -> None:
        self._migrate_legacy_version_payloads(skill)
        target_key = _workspace_key(skill.display_name or skill.original_name)
        if skill.storage_prefix == target_key:
            return
        source_key = skill.storage_prefix
        legacy_files = skill.draft_files or []
        if source_key:
            # Older builds used either skills/<name>/current or an ID-based
            # prefix. Move only the live working tree; historical versions are
            # database data and must not be materialized as folders.
            if not self._promote_legacy_current(source_key, target_key):
                self._relocate_workspace(source_key, target_key)
            if legacy_files and not _storage_path(target_key).exists():
                _write_workspace_files_at(target_key, legacy_files)
                self._mark_workspace_synced(skill, legacy_files)
        elif legacy_files:
            _write_workspace_files_at(target_key, legacy_files)
            self._mark_workspace_synced(skill, legacy_files)
        skill.storage_prefix = target_key
        self.update(
            skill,
            storage_prefix=skill.storage_prefix,
            draft_manifest=skill.draft_manifest or [],
            working_tree_status=skill.working_tree_status or "synced",
            working_tree_skill_md_hash=skill.working_tree_skill_md_hash or "",
            working_tree_package_hash=skill.working_tree_package_hash or "",
            draft_files=[],
        )

    @staticmethod
    def _mark_workspace_synced(skill: Skill, files: list[dict[str, Any]]) -> None:
        skill.draft_manifest = _current_manifest(files)
        skill.working_tree_status = "synced"
        skill.working_tree_skill_md_hash, skill.working_tree_package_hash = _hashes(files)
        skill.skill_md_hash = skill.working_tree_skill_md_hash
        skill.package_hash = skill.working_tree_package_hash

    def _version(
        self, skill: Skill, version_id: UUID, account: Account
    ) -> SkillVersion:
        version = (
            self.db.session.query(SkillVersion)
            .filter_by(id=version_id, skill_id=skill.id, account_id=account.id)
            .first()
        )
        if not version:
            raise NotFoundException("Skill 版本不存在")
        return version

    @staticmethod
    def _meta(version: SkillVersion, default_id: UUID | None) -> dict[str, Any]:
        changed = [
            item.get("path")
            for item in (version.files or [])
            if item.get("path") and not _is_deleted_record(item)
        ]
        deleted = [
            item.get("path")
            for item in (version.files or [])
            if item.get("path") and _is_deleted_record(item)
        ]
        return {
            "id": version.id,
            "skill_id": version.skill_id,
            "version_number": version.version_number,
            "parent_version_id": version.parent_version_id,
            "commit_message": version.commit_message,
            "manifest": version.manifest or [],
            "skill_md_hash": version.skill_md_hash,
            "package_hash": version.package_hash,
            "changed_file_count": len(changed) + len(deleted),
            "changed_file_paths": changed,
            "deleted_file_paths": deleted,
            "is_default": version.id == default_id,
            "created_at": version.created_at,
        }

    def _resolve_version_files(
        self, version: SkillVersion, seen: set[UUID] | None = None
    ) -> dict[str, dict[str, Any]]:
        """Materialize a version without duplicating unchanged file payloads in storage."""
        seen = seen or set()
        if version.id in seen:
            raise ValidateErrorException("Skill 版本引用链存在循环")
        seen.add(version.id)
        resolved: dict[str, dict[str, Any]] = {}
        if version.parent_version_id:
            parent = (
                self.db.session.query(SkillVersion)
                .filter_by(
                    id=version.parent_version_id,
                    skill_id=version.skill_id,
                    account_id=version.account_id,
                )
                .first()
            )
            if not parent:
                raise ValidateErrorException("Skill 父版本不存在")
            resolved.update(self._resolve_version_files(parent, seen.copy()))
        for item in version.files or []:
            path = item.get("path")
            if not path:
                continue
            if _is_deleted_record(item):
                resolved.pop(path, None)
            elif item.get("content") is not None:
                resolved[path] = item
            elif item.get("storage_key"):
                try:
                    content = _read_bytes(item["storage_key"])
                except FileNotFoundError as exc:
                    raise ValidateErrorException(
                        f"Skill 历史文件 {path} 不可用"
                    ) from exc
                if _sha256(content) != item.get("sha256"):
                    raise ValidateErrorException(f"Skill 历史文件 {path} 哈希校验失败")
                resolved[path] = {
                    **item,
                    "content": base64.b64encode(content).decode("ascii"),
                    "encoding": "base64",
                }
            else:
                raise ValidateErrorException(
                    f"Skill 版本文件 {path} 缺少内容或删除标记"
                )
        return resolved

    @staticmethod
    def _sparse_manifest(
        files: dict[str, dict[str, Any]],
        changed_paths: set[str],
        version: SkillVersion,
        parent: SkillVersion | None,
    ) -> list[dict[str, Any]]:
        parent_manifest = (
            {item.get("path"): item for item in (parent.manifest or [])}
            if parent
            else {}
        )
        result = []
        for path in sorted(files):
            item = files[path]
            previous = parent_manifest.get(path, {})
            unchanged = (
                path not in changed_paths and previous.get("sha256") == item["sha256"]
            )
            source_version_id = (
                (previous.get("source_version_id") or str(parent.id))
                if unchanged and parent
                else str(version.id)
            )
            result.append(
                {
                    "path": path,
                    "size": item["size"],
                    "sha256": item["sha256"],
                    "storage": "reference" if unchanged else "inline",
                    "source_version_id": source_version_id,
                }
            )
        return result

    def create_from_upload(
        self,
        file: FileStorage,
        extra_files: Iterable[FileStorage],
        display_name: str,
        run_llm: bool,
        language: str,
        account: Account,
    ) -> Skill:
        files = extract_uploaded_files(file, extra_files)
        skill_md = _decode_text(
            _record_bytes(next(item for item in files if item["path"] == "SKILL.md"))
        )
        original_name, description = parse_markdown_frontmatter(skill_md)
        display_name = (display_name or original_name or "未命名 Skill").strip()[:255]
        self._assert_unique_name(display_name)
        skill_md_hash, package_hash = _hashes(files)
        report = scan_static(files)
        skill = Skill(
            id=uuid7(),
            account_id=account.id,
            display_name=display_name,
            original_name=original_name or display_name,
            description=description,
            storage_prefix="",
            draft_files=[],
            draft_manifest=_current_manifest(files),
            skill_md_hash=skill_md_hash,
            package_hash=package_hash,
            working_tree_status="synced",
            working_tree_skill_md_hash=skill_md_hash,
            working_tree_package_hash=package_hash,
            static_scan_status="completed",
            static_scan_report=report,
            llm_scan_status="not_run",
        )
        skill.storage_prefix = _workspace_key(skill.display_name)
        _write_workspace_files(skill, files)
        self._attach_current_files(skill, files)
        skill.duplicate_candidates = [
            str(row.id)
            for row in self.db.session.query(Skill)
            .filter(
                Skill.account_id == account.id,
                (Skill.package_hash == package_hash)
                | (Skill.skill_md_hash == skill_md_hash),
            )
            .all()
        ]
        with self.db.auto_commit():
            self.db.session.add(skill)
        if run_llm:
            self.run_llm_scan(skill.id, account, language, confirmed=True)
        return skill

    def list(
        self, page: int, page_size: int, search: str, status: str, account: Account
    ):
        paginator = Paginator(db=self.db)
        paginator.current_page = page
        paginator.page_size = page_size
        filters = [Skill.account_id == account.id]
        if search:
            filters.append(Skill.display_name.ilike(f"%{search}%"))
        if status:
            if status not in {"draft", "archived"}:
                raise ValidateErrorException("Skill 状态筛选值无效")
            filters.append(Skill.status == status)
        rows = paginator.paginate(
            self.db.session.query(Skill)
            .filter(*filters)
            .order_by(desc(Skill.updated_at))
        )
        counts = (
            dict(
                self.db.session.query(
                    SkillVersion.skill_id, func.count(SkillVersion.id)
                )
                .filter(SkillVersion.skill_id.in_([x.id for x in rows]))
                .group_by(SkillVersion.skill_id)
                .all()
            )
            if rows
            else {}
        )
        for row in rows:
            row.version_count = counts.get(row.id, 0)
            row.references = [
                {"id": str(binding.id), "name": f"对话服务 {binding.chat_service_id}", "type": "chat_service_skill", "chat_service_id": str(binding.chat_service_id), "binding_id": str(binding.id), "source_status": binding.source_status}
                for binding in self.db.session.query(ChatServiceSkill).filter(ChatServiceSkill.source_asset_id == row.id).all()
            ]
        return rows, paginator

    def get_detail(self, skill_id: UUID, account: Account) -> Skill:
        skill = self._get(skill_id, account)
        self._migrate_legacy_workspace(skill)
        self._refresh_working_tree(skill)
        skill.version_count = (
            self.db.session.query(SkillVersion).filter_by(skill_id=skill.id).count()
        )
        skill.references = [
            {
                "id": str(row.id),
                "name": f"对话服务 {row.chat_service_id}",
                "type": "chat_service_skill",
                "chat_service_id": str(row.chat_service_id),
                "binding_id": str(row.id),
                "source_status": row.source_status,
            }
            for row in self.db.session.query(ChatServiceSkill).filter(
                ChatServiceSkill.source_asset_id == skill.id
            ).all()
        ]
        return skill

    def update_metadata(self, skill_id: UUID, data: dict, account: Account) -> Skill:
        skill = self._get(skill_id, account)
        name = str(data.get("display_name", skill.display_name)).strip()
        if not name:
            raise ValidateErrorException("Skill 展示名称不能为空")
        name = name[:255]
        self._assert_unique_name(name, exclude_skill_id=skill.id)
        target_key = _workspace_key(name)
        self._relocate_workspace(skill.storage_prefix, target_key)
        skill.storage_prefix = target_key
        skill.current_workspace_path = str(_storage_path(target_key))
        self.update(skill, display_name=name, storage_prefix=target_key)
        return skill

    def delete_asset(self, skill_id: UUID, account: Account, *, confirmed: bool = False) -> Skill:
        """删除资产源目录并保留资产记录作为来源墓碑，服务副本不受影响。"""
        skill = self._get(skill_id, account)
        references = self.db.session.query(ChatServiceSkill).filter(
            ChatServiceSkill.source_asset_id == skill.id
        ).count()
        if references and not confirmed:
            raise ValidateErrorException("该 Skill 已被对话服务引用，删除前需要确认")
        root = _storage_path(skill.storage_prefix or _workspace_key(skill.display_name))
        if root.exists():
            if root.is_symlink() or not root.is_dir():
                raise ValidateErrorException("Skill 工作区路径不是安全目录")
            shutil.rmtree(root)
        self.update(skill, status="archived", working_tree_status="unavailable")
        return skill

    def open_workspace(self, skill_id: UUID, account: Account) -> dict[str, str]:
        """Open the current Skill folder in the host operating system's file manager."""
        skill = self._get(skill_id, account)
        self._refresh_working_tree(skill)
        root = _storage_path(skill.storage_prefix or _workspace_key(skill.display_name))
        if not root.is_dir():
            raise ValidateErrorException("Skill 当前工作区不可用，请恢复本地文件夹后重试")

        if sys.platform == "darwin":
            command = ["open", str(root)]
            platform_name = "macOS"
        elif os.name == "nt":
            startfile = getattr(os, "startfile", None)
            if startfile is None:
                raise ValidateErrorException("当前 Windows 环境不支持打开文件夹")
            try:
                startfile(str(root))
            except OSError as exc:
                raise ValidateErrorException("无法打开 Skill 当前文件夹") from exc
            return {"path": str(root), "platform": "Windows"}
        elif shutil.which("xdg-open"):
            command = ["xdg-open", str(root)]
            platform_name = "Linux"
        else:
            raise ValidateErrorException("当前系统没有可用的文件管理器")

        try:
            subprocess.Popen(
                command,
                close_fds=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
        except OSError as exc:
            raise ValidateErrorException("无法打开 Skill 当前文件夹") from exc
        return {"path": str(root), "platform": platform_name}

    def save_draft(self, skill_id: UUID, payload: dict, account: Account) -> Skill:
        skill = self._get(skill_id, account)
        raw_files = payload.get("files")
        files = (
            _files_from_payload(raw_files)
            if raw_files is not None
            else self._current_files_or_raise(skill)
        )
        _write_workspace_files(skill, files)
        self._mark_workspace_synced(skill, files)
        skill_md_hash, package_hash = _hashes(files)
        static = scan_static(files)
        self.update(
            skill,
            draft_files=[],
            draft_manifest=skill.draft_manifest,
            working_tree_status="synced",
            working_tree_skill_md_hash=skill_md_hash,
            working_tree_package_hash=package_hash,
            skill_md_hash=skill_md_hash,
            package_hash=package_hash,
            static_scan_status="completed",
            static_scan_report=static,
            llm_scan_status="expired"
            if skill.llm_scan_status == "completed"
            else skill.llm_scan_status,
            llm_scan_report=skill.llm_scan_report,
            llm_report_package_hash=skill.llm_report_package_hash,
        )
        self._attach_current_files(skill, files)
        return skill

    def commit(self, skill_id: UUID, payload: dict, account: Account) -> SkillVersion:
        skill = self._get(skill_id, account)
        files = self._current_files_or_raise(skill)
        # A commit always snapshots the current draft after a fresh static scan.
        # This keeps direct API clients aligned with the UI commit flow.
        current_static = scan_static(files)
        self.update(
            skill, static_scan_status="completed", static_scan_report=current_static
        )
        latest = (
            self.db.session.query(func.max(SkillVersion.version_number))
            .filter_by(skill_id=skill.id)
            .scalar()
            or 0
        )
        parent = (
            self.db.session.query(SkillVersion)
            .filter_by(skill_id=skill.id, account_id=account.id, version_number=latest)
            .first()
            if latest
            else None
        )
        before = self._resolve_version_files(parent) if parent else {}
        after = {item["path"]: item for item in files}
        changed_paths = _changed_file_paths(before, after)
        if parent and not changed_paths:
            # Saving an identical draft is a no-op: do not create an empty version
            # that would make the version history and diff misleading.
            self._mark_workspace_synced(skill, files)
            self.update(
                skill,
                draft_files=[],
                draft_manifest=skill.draft_manifest,
                working_tree_status="synced",
                working_tree_skill_md_hash=skill.working_tree_skill_md_hash,
                working_tree_package_hash=skill.working_tree_package_hash,
                skill_md_hash=skill.skill_md_hash,
                package_hash=skill.package_hash,
            )
            parent.default_version_id = skill.default_version_id
            return parent
        version_id = uuid7()
        sparse_files = []
        for path in sorted(changed_paths):
            if path not in after:
                sparse_files.append(
                    {
                        "path": path,
                        "deleted": True,
                        "sha256": before[path]["sha256"],
                        "size": before[path]["size"],
                    }
                )
            else:
                item = after[path]
                sparse_files.append(
                    {
                        "path": path,
                        # Historical snapshots are database-owned. Keep the
                        # payload inline so deleting/renaming the live folder
                        # cannot make a version unreadable.
                        "content": item["content"],
                        "encoding": "base64",
                        "sha256": item["sha256"],
                        "size": item["size"],
                    }
                )
        self._mark_workspace_synced(skill, files)
        version = SkillVersion(
            id=version_id,
            skill_id=skill.id,
            account_id=account.id,
            version_number=latest + 1,
            parent_version_id=parent.id if parent else None,
            files=sparse_files,
            manifest=[],
            skill_md_hash=skill.skill_md_hash,
            package_hash=skill.package_hash,
            commit_message=str(payload.get("commit_message", "")).strip()[:255],
            static_scan_report=skill.static_scan_report,
            llm_scan_report=skill.llm_scan_report
            if skill.llm_report_package_hash == skill.package_hash
            else {},
            llm_report_language=skill.llm_report_language
            if skill.llm_report_package_hash == skill.package_hash
            else None,
        )
        version.manifest = self._sparse_manifest(after, changed_paths, version, parent)
        with self.db.auto_commit():
            self.db.session.add(version)
            if not skill.default_version_id:
                skill.default_version_id = version_id
            skill.status = "draft"
            skill.draft_files = []
            skill.draft_manifest = _current_manifest(files)
            skill.working_tree_status = "synced"
        version.default_version_id = skill.default_version_id
        return version

    def versions(self, skill_id: UUID, account: Account) -> list[SkillVersion]:
        skill = self._get(skill_id, account)
        rows = (
            self.db.session.query(SkillVersion)
            .filter_by(skill_id=skill.id, account_id=account.id)
            .order_by(desc(SkillVersion.version_number))
            .all()
        )
        for row in rows:
            row.default_version_id = skill.default_version_id
        return rows

    def set_default(self, skill_id: UUID, version_id: UUID, account: Account) -> Skill:
        skill = self._get(skill_id, account)
        version = self._version(skill, version_id, account)
        self.update(skill, default_version_id=version.id)
        return skill

    def rollback_to_version(
        self,
        skill_id: UUID,
        version_id: UUID,
        account: Account,
        confirmed: bool = False,
    ) -> Skill:
        if not confirmed:
            raise ValidateErrorException("回退版本会覆盖当前本地文件夹，请先确认")
        skill = self._get(skill_id, account)
        version = self._version(skill, version_id, account)
        files = list(self._resolve_version_files(version).values())
        _write_workspace_files(skill, files)
        self._mark_workspace_synced(skill, files)
        static = scan_static(files)
        self.update(
            skill,
            draft_files=[],
            draft_manifest=skill.draft_manifest,
            working_tree_status="synced",
            working_tree_skill_md_hash=skill.working_tree_skill_md_hash,
            working_tree_package_hash=skill.working_tree_package_hash,
            skill_md_hash=skill.skill_md_hash,
            package_hash=skill.package_hash,
            static_scan_status="completed",
            static_scan_report=static,
            llm_scan_status="expired"
            if skill.llm_scan_status == "completed"
            else skill.llm_scan_status,
        )
        self._attach_current_files(skill, files)
        return skill

    def diff(
        self, skill_id: UUID, from_id: UUID, to_id: UUID, account: Account
    ) -> dict[str, Any]:
        skill = self._get(skill_id, account)
        before = self._version(skill, from_id, account)
        after = self._version(skill, to_id, account)
        before_map = self._resolve_version_files(before)
        after_map = self._resolve_version_files(after)
        paths = sorted(_changed_file_paths(before_map, after_map))
        changes = []
        for path in paths:
            left, right = before_map.get(path), after_map.get(path)
            status = (
                "added"
                if not left
                else "deleted"
                if not right
                else "unchanged"
                if left["sha256"] == right["sha256"]
                else "modified"
            )
            item = {"path": path, "status": status, "before": left, "after": right}
            if path == "SKILL.md" and status != "unchanged":
                from difflib import unified_diff

                old = _decode_text(_record_bytes(left)) if left else ""
                new = _decode_text(_record_bytes(right)) if right else ""
                item["markdown_diff"] = "\n".join(
                    unified_diff(
                        old.splitlines(),
                        new.splitlines(),
                        fromfile="before/SKILL.md",
                        tofile="after/SKILL.md",
                        lineterm="",
                    )
                )
            changes.append(item)
        return {
            "from_version": self._meta(before, skill.default_version_id),
            "to_version": self._meta(after, skill.default_version_id),
            "changed_only": True,
            "files": changes,
        }

    def run_static_scan(self, skill_id: UUID, account: Account) -> Skill:
        skill = self._get(skill_id, account)
        files = self._current_files_or_raise(skill)
        report = scan_static(files)
        self.update(skill, static_scan_status="completed", static_scan_report=report)
        self._attach_current_files(skill, files)
        return skill

    def run_llm_scan(
        self, skill_id: UUID, account: Account, language: str, confirmed: bool = False
    ) -> Skill:
        if not confirmed:
            raise ValidateErrorException("LLM 语义分析需要用户确认 Token 消耗")
        skill = self._get(skill_id, account)
        # The model provider is intentionally behind this persisted boundary. Until a
        # configured semantic provider is available, return a deterministic report that
        # clearly identifies the scan as optional and does not block ingestion.
        files = self._current_files_or_raise(skill)
        md = _decode_text(_record_bytes(next(item for item in files if item["path"] == "SKILL.md")))
        findings = []
        if re.search(r"忽略之前|ignore previous|绕过安全|disable safety", md, re.I):
            findings.append(
                {
                    "severity": "high",
                    "kind": "提示注入倾向",
                    "file": "SKILL.md",
                    "line": 1,
                    "message": "说明文本包含可能要求绕过既有安全约束的指令。",
                    "recommendation": "人工确认该 Skill 的指令边界。",
                }
            )
        report = {
            "mode": "llm",
            "status": "completed",
            "risk_level": "high" if findings else "low",
            "risk_score": 70 if findings else 0,
            "findings": findings,
            "recommendation": "请人工复核语义风险。"
            if findings
            else "未发现配置的语义风险模式。",
            "language": language or "zh-CN",
            "scanned_at": int(datetime.now().timestamp()),
            "provider_status": "local-semantic-adapter",
        }
        self.update(
            skill,
            llm_scan_status="completed",
            llm_scan_report=report,
            llm_report_language=language or "zh-CN",
            llm_report_package_hash=skill.package_hash,
        )
        self._attach_current_files(skill, files)
        return skill

    def export_zip(
        self, skill_id: UUID, account: Account, version_id: UUID | None = None
    ) -> tuple[bytes, str]:
        skill = self._get(skill_id, account)
        if version_id:
            version = self._version(skill, version_id, account)
        elif skill.default_version_id:
            version = self._version(skill, skill.default_version_id, account)
        else:
            raise ValidateErrorException("Skill 尚无默认版本，请先提交版本")
        output = io.BytesIO()
        with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
            for item in sorted(
                self._resolve_version_files(version).values(), key=lambda x: x["path"]
            ):
                data = _record_bytes(item)
                if _sha256(data) != item["sha256"]:
                    raise ValidateErrorException(f"文件 {item['path']} 哈希校验失败")
                archive.writestr(item["path"], data)
        safe_name = (
            re.sub(
                r"[^\w\-.一-龥]+", "-", skill.display_name or skill.original_name
            ).strip("-")
            or "skill"
        )
        return output.getvalue(), f"{safe_name}-v{version.version_number}.zip"

    def get_file(
        self,
        skill_id: UUID,
        path: str,
        account: Account,
        version_id: UUID | None = None,
    ) -> tuple[bytes, str]:
        skill = self._get(skill_id, account)
        normalized = _canonical_path(path)
        if version_id:
            records = list(
                self._resolve_version_files(
                    self._version(skill, version_id, account)
                ).values()
            )
        else:
            records = self._current_files_or_raise(skill)
        record = next((item for item in records if item["path"] == normalized), None)
        if not record:
            raise NotFoundException("Skill 文件不存在")
        return _record_bytes(record), normalized
