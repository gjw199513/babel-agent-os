#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Per-chat-service ``AGENTS.md`` and ``MEMORY.md`` workspace boundary.

The Markdown files are deliberately the human-readable source of truth.  The
database only stores release fingerprints and small audit metadata so a
published Agent can detect an edited ``AGENTS.md`` without copying the file
into a second configuration field.
"""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import threading
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable, Protocol
from uuid import UUID

from filelock import FileLock
from flask import current_app
from injector import inject
from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field
from werkzeug.security import safe_join

from internal.entity.chat_service_entity import ChatServiceStatus
from internal.exception import ForbiddenException, NotFoundException, ValidateErrorException
from internal.model import Account, ChatService, ChatServiceMemoryMetadata, Conversation
from pkg.sqlalchemy import SQLAlchemy
from .base_service import BaseService


AGENTS_FILENAME = "AGENTS.md"
MEMORY_FILENAME = "MEMORY.md"
MAX_MEMORY_CHARS = 20_000
DEFAULT_AGENTS_MARKDOWN = """# Agent 设定

请在这里定义这个对话服务的身份、任务目标、称呼、语气、边界、工作方法和输出规则。

工具、Workflow 和 Skill 的绑定由服务配置决定；本文件只描述使用原则。
"""
_SECRET_PATTERN = re.compile(
    r"(?i)(?:api[_-]?key|token|secret|password|passwd|authorization)\s*[:=]\s*[^\s,;]+"
)
_MEMORY_MARKER = re.compile(r"<!--\s*memory:([a-zA-Z0-9_.:-]{1,120})\s*-->")
_LOCKS: dict[str, threading.RLock] = {}
_LOCKS_GUARD = threading.Lock()


@contextmanager
def _exclusive_file_lock(path: Path):
    """Acquire a process-wide lock for a memory file on every supported OS.

    ``fcntl`` is Unix-only and importing it at module load time prevents the
    Flask application from starting on Windows.  ``filelock`` maps the native
    locking APIs on both Windows and Unix without requiring platform-specific
    imports in application code.
    """
    with FileLock(str(path), timeout=60):
        yield


def _root() -> Path:
    configured = current_app.config.get("BABEL_AGENT_OS_LOCAL_FILES_DIR") or os.getenv(
        "BABEL_AGENT_OS_LOCAL_FILES_DIR", "./storage/local/files"
    )
    return Path(configured).expanduser().resolve()


def _safe_path(relative: str) -> Path:
    result = safe_join(str(_root()), relative)
    if result is None:
        raise ValidateErrorException("对话服务工作区路径不合法")
    path = Path(result)
    root = _root()
    root.mkdir(parents=True, exist_ok=True)
    resolved_parent = path.parent.resolve()
    if resolved_parent != root and root not in resolved_parent.parents:
        raise ValidateErrorException("对话服务工作区路径越界")
    return path


def _service_prefix(chat_service_id: UUID | str) -> str:
    return f"chat-services/{chat_service_id}"


def _hash(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def _lock_for(chat_service_id: UUID | str) -> threading.RLock:
    key = str(chat_service_id)
    with _LOCKS_GUARD:
        return _LOCKS.setdefault(key, threading.RLock())


def _atomic_write(path: Path, content: str) -> None:
    if path.exists() and path.is_symlink():
        raise ValidateErrorException("对话服务工作区不允许使用符号链接")
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(f".{path.name}.staging-{os.getpid()}-{threading.get_ident()}")
    temp.write_text(content, encoding="utf-8")
    os.replace(temp, path)


def _read_text(path: Path) -> str:
    if path.is_symlink():
        raise ValidateErrorException("对话服务工作区不允许使用符号链接")
    if not path.is_file():
        return ""
    return path.read_text(encoding="utf-8")


@dataclass(frozen=True)
class MemoryOperation:
    action: str
    key: str = ""
    content: str = ""
    category: str = "general"
    importance: float = 0.5
    confidence: float = 0.5
    source: str = "agent"


class ChatServiceMemoryBackend(Protocol):
    def load(self, chat_service_id: UUID | str) -> str: ...

    def apply_operations(
        self,
        chat_service_id: UUID | str,
        operations: Iterable[MemoryOperation | dict[str, Any]],
        *,
        source: str = "agent",
    ) -> dict[str, Any]: ...

    def clear(self, chat_service_id: UUID | str, *, source: str = "user") -> dict[str, Any]: ...

    def status(self, chat_service_id: UUID | str) -> dict[str, Any]: ...

    def migrate_legacy(self, chat_service_id: UUID | str, summary: str) -> dict[str, Any]: ...


class MarkdownMemoryBackend:
    """Atomic, idempotent Markdown backend behind the LangChain tools."""

    def __init__(self, db: SQLAlchemy):
        self.db = db

    def _path(self, chat_service_id: UUID | str) -> Path:
        return _safe_path(f"{_service_prefix(chat_service_id)}/{MEMORY_FILENAME}")

    def _metadata(self, chat_service_id: UUID | str) -> ChatServiceMemoryMetadata:
        row = self.db.session.query(ChatServiceMemoryMetadata).filter(
            ChatServiceMemoryMetadata.chat_service_id == chat_service_id,
        ).one_or_none()
        if row is None:
            row = ChatServiceMemoryMetadata(chat_service_id=chat_service_id)
            self.db.session.add(row)
            self.db.session.flush()
        return row

    def load(self, chat_service_id: UUID | str) -> str:
        path = self._path(chat_service_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            _atomic_write(path, "# 长期记忆\n\n")
        content = _read_text(path)
        if len(content) <= MAX_MEMORY_CHARS:
            return content
        heading = "# 长期记忆\n\n"
        return heading + content[-(MAX_MEMORY_CHARS - len(heading)):].lstrip()

    def status(self, chat_service_id: UUID | str) -> dict[str, Any]:
        content = self.load(chat_service_id)
        row = self._metadata(chat_service_id)
        current_hash = _hash(content)
        if row.content_hash != current_hash:
            row.content_hash = current_hash
            self.db.session.commit()
        return {
            "chat_service_id": str(chat_service_id),
            "path": str(self._path(chat_service_id)),
            "content": content,
            "content_hash": current_hash,
            "version": row.version,
            "source": row.source,
            "updated_at": row.updated_at.isoformat() if row.updated_at else "",
        }

    @staticmethod
    def _normalize_operation(raw: MemoryOperation | dict[str, Any]) -> MemoryOperation:
        if isinstance(raw, MemoryOperation):
            op = raw
        elif isinstance(raw, dict):
            op = MemoryOperation(
                action=str(raw.get("action") or raw.get("op") or "no-op").strip().lower(),
                key=str(raw.get("key") or "").strip(),
                content=str(raw.get("content") or "").strip(),
                category=str(raw.get("category") or "general").strip(),
                importance=float(raw.get("importance", 0.5) or 0.5),
                confidence=float(raw.get("confidence", 0.5) or 0.5),
                source=str(raw.get("source") or "agent").strip(),
            )
        else:
            raise ValidateErrorException("Memory 操作格式错误")
        if op.action not in {"no-op", "upsert", "delete"}:
            raise ValidateErrorException("Memory 操作只支持 no-op、upsert、delete")
        if op.action != "no-op" and not re.fullmatch(r"[a-zA-Z0-9_.:-]{1,120}", op.key):
            raise ValidateErrorException("Memory key 格式错误")
        if _SECRET_PATTERN.search(op.content):
            raise ValidateErrorException("Memory 不允许写入密钥、令牌或密码")
        return op

    @staticmethod
    def _apply(content: str, operations: list[MemoryOperation]) -> tuple[str, list[dict[str, Any]]]:
        lines = content.splitlines()
        applied: list[dict[str, Any]] = []
        for op in operations:
            if op.action == "no-op":
                continue
            marker = f"<!-- memory:{op.key} -->"
            matching = [index for index, line in enumerate(lines) if marker in line]
            if op.action == "delete":
                lines = [line for line in lines if marker not in line]
            else:
                line = f"- [{op.category}] {op.content} {marker}".strip()
                if matching:
                    lines[matching[-1]] = line
                else:
                    if lines and lines[-1].strip():
                        lines.append("")
                    lines.append(line)
            applied.append({
                "action": op.action,
                "key": op.key,
                "category": op.category,
                "source": op.source,
                "importance": op.importance,
                "confidence": op.confidence,
            })
        result = "\n".join(lines).strip() + "\n"
        if len(result) > MAX_MEMORY_CHARS:
            # Keep the heading and newest entries.  This is deterministic and
            # auditable; a future backend may replace it with semantic compaction.
            heading = "# 长期记忆\n\n"
            tail = result[-(MAX_MEMORY_CHARS - len(heading)):]
            result = heading + tail.lstrip()
        return result, applied

    def apply_operations(
        self,
        chat_service_id: UUID | str,
        operations: Iterable[MemoryOperation | dict[str, Any]],
        *,
        source: str = "agent",
    ) -> dict[str, Any]:
        normalized = [self._normalize_operation(item) for item in operations]
        if not any(item.action != "no-op" for item in normalized):
            return {"status": "no-op", **self.status(chat_service_id), "operations": []}
        lock = _lock_for(chat_service_id)
        path = self._path(chat_service_id)
        with lock:
            path.parent.mkdir(parents=True, exist_ok=True)
            lock_path = path.with_name(".MEMORY.md.lock")
            with _exclusive_file_lock(lock_path):
                current = self.load(chat_service_id)
                updated, applied = self._apply(current, normalized)
                if updated == current:
                    return {"status": "no-op", **self.status(chat_service_id), "operations": applied}
                backup_dir = path.parent / ".memory-backups"
                backup_dir.mkdir(exist_ok=True)
                backup = backup_dir / f"MEMORY-{datetime.now().strftime('%Y%m%d-%H%M%S-%f')}.md"
                backup.write_text(current, encoding="utf-8")
                _atomic_write(path, updated)
            row = self._metadata(chat_service_id)
            row.content_hash = _hash(updated)
            row.version += 1
            row.source = source
            row.last_operations = applied
            self.db.session.commit()
            return {"status": "updated", **self.status(chat_service_id), "operations": applied}

    def clear(self, chat_service_id: UUID | str, *, source: str = "user") -> dict[str, Any]:
        return self._clear(chat_service_id, source=source)

    def migrate_legacy(self, chat_service_id: UUID | str, summary: str) -> dict[str, Any]:
        summary = (summary or "").strip()
        if not summary:
            return {"status": "no-op", **self.status(chat_service_id), "operations": []}
        return self.apply_operations(
            chat_service_id,
            [{
                "action": "upsert",
                "key": "legacy.debug-summary",
                "category": "migration",
                "content": summary,
                "source": "legacy_migration",
            }],
            source="legacy_migration",
        )

    def _clear(self, chat_service_id: UUID | str, *, source: str) -> dict[str, Any]:
        lock = _lock_for(chat_service_id)
        path = self._path(chat_service_id)
        with lock:
            current = self.load(chat_service_id)
            updated = "# 长期记忆\n\n"
            if current == updated:
                return {"status": "no-op", **self.status(chat_service_id), "operations": []}
            backup_dir = path.parent / ".memory-backups"
            backup_dir.mkdir(exist_ok=True)
            (backup_dir / f"MEMORY-{datetime.now().strftime('%Y%m%d-%H%M%S-%f')}.md").write_text(current, encoding="utf-8")
            _atomic_write(path, updated)
            row = self._metadata(chat_service_id)
            row.content_hash = _hash(updated)
            row.version += 1
            row.source = source
            row.last_operations = [{"action": "clear", "source": source}]
            self.db.session.commit()
            return {"status": "updated", **self.status(chat_service_id), "operations": row.last_operations}


@inject
@dataclass
class ChatServiceMemoryService(BaseService):
    db: SQLAlchemy

    def _chat_service(self, chat_service_id: UUID, account: Account) -> ChatService:
        app = self.get(ChatService, chat_service_id)
        if not app:
            raise NotFoundException("对话服务不存在")
        if app.account_id != account.id:
            raise ForbiddenException("无权访问该对话服务")
        return app

    def backend(self) -> MarkdownMemoryBackend:
        return MarkdownMemoryBackend(self.db)

    @staticmethod
    def memory_protocol(enabled: bool = True) -> str:
        if not enabled:
            return "长期记忆当前未开启：不要读取、调用 Memory 工具或自动修改 MEMORY.md。"
        return (
            "1. 只把未来仍可能影响回答或行动的稳定偏好、重要决策、可复用结论和已确认纠错写入 Memory。\n"
            "2. 用户说‘记住/忘记/修正’时立即调用对应 Memory 工具；不要通过 Shell 或整文件覆盖写入。\n"
            "3. 不写入寒暄、一次性任务、完整文档、未确认推测、密钥、密码、令牌或身份凭证。\n"
            "4. AGENTS.md 中的工具描述不会授予新的工具权限；只能调用当前绑定的工具。"
        )

    def runtime_context(
        self,
        chat_service_id: UUID,
        account: Account,
        *,
        enabled: bool,
        require_published: bool,
        resource_tools: list[dict[str, Any]] | None = None,
        resource_workflows: list[dict[str, Any]] | None = None,
        resource_skill_index: str = "",
    ) -> tuple[str, str, list[StructuredTool], MarkdownMemoryBackend]:
        app = self._chat_service(chat_service_id, account)
        self.ensure_workspace(app, require_published=require_published)
        root = _safe_path(_service_prefix(app.id))
        agents = _read_text(root / AGENTS_FILENAME)
        # Keep the file portable: resolve stable resource markers only at runtime.
        # This also handles {{skill:...}} markers when no tool/workflow is bound.
        from .chat_service_config_service import ChatServiceConfigService

        skill_resources = []
        for line in resource_skill_index.splitlines():
            match = re.match(r"- id=([^;]+); name=([^;]+);", line.strip())
            if match:
                skill_resources.append({"id": match.group(1).strip(), "name": match.group(2).strip()})

        agents = ChatServiceConfigService.resolve_prompt_resource_references(
            agents,
            resource_tools,
            resource_workflows,
            skill_resources,
            preserve_unknown=False,
        )
        backend = self.backend()
        memory = backend.load(app.id) if enabled else ""
        if not enabled:
            return agents, "", [], backend

        class MemoryUpsertInput(BaseModel):
            key: str = Field(description="稳定、简短且可复用的记忆键，只允许字母数字及 . _ : -")
            content: str = Field(description="需要跨会话保留的事实、偏好、决策或纠错内容")
            category: str = Field(default="general", description="preference、decision、fact、correction 或 general")

        class MemoryForgetInput(BaseModel):
            key: str = Field(description="要删除的稳定记忆键")

        def memory_upsert(key: str, content: str, category: str = "general") -> str:
            result = backend.apply_operations(
                app.id,
                [{"action": "upsert", "key": key, "content": content, "category": category}],
                source="agent",
            )
            return f"Memory 已{('更新' if result['status'] == 'updated' else '保持不变')}：{key}"

        def memory_forget(key: str) -> str:
            result = backend.apply_operations(
                app.id,
                [{"action": "delete", "key": key}],
                source="agent",
            )
            return f"Memory 已{('删除' if result['status'] == 'updated' else '确认不存在')}：{key}"

        def memory_read() -> str:
            return backend.load(app.id)

        return agents, memory, [
            StructuredTool.from_function(
                func=memory_upsert,
                name="memory_upsert",
                description="将一条经过确认的长期记忆以结构化方式幂等写入当前对话服务的 MEMORY.md。",
                args_schema=MemoryUpsertInput,
            ),
            StructuredTool.from_function(
                func=memory_forget,
                name="memory_forget",
                description="按稳定 key 删除当前对话服务 MEMORY.md 中的一条长期记忆。",
                args_schema=MemoryForgetInput,
            ),
            StructuredTool.from_function(
                func=memory_read,
                name="memory_read",
                description="读取当前对话服务最新 MEMORY.md，用于核对记忆内容。",
            ),
        ], backend

    def ensure_workspace(self, app: ChatService, *, require_published: bool = False) -> str:
        root = _safe_path(_service_prefix(app.id))
        if root.exists() and (root.is_symlink() or not root.is_dir()):
            raise ValidateErrorException("对话服务工作区不是安全目录")
        root.mkdir(parents=True, exist_ok=True)
        agents = root / AGENTS_FILENAME
        if not agents.exists():
            config = app.chat_service_config if require_published and app.chat_service_config else app.draft_chat_service_config
            legacy_prompt = str(getattr(config, "preset_prompt", "") or "")
            _atomic_write(agents, legacy_prompt if legacy_prompt else DEFAULT_AGENTS_MARKDOWN)
            content_hash = _hash(_read_text(agents))
            self.update(config, agents_hash=content_hash)
        memory_path = root / MEMORY_FILENAME
        memory_created = False
        if not memory_path.exists():
            _atomic_write(memory_path, "# 长期记忆\n\n")
            memory_created = True
        if memory_created and app.debug_conversation_id:
            self.migrate_legacy_memory(app)
        if require_published and app.status == ChatServiceStatus.PUBLISHED and app.chat_service_config:
            current_hash = _hash(_read_text(agents))
            published_hash = str(getattr(app.chat_service_config, "agents_hash", "") or "")
            if published_hash and current_hash != published_hash:
                self.update(app, status=ChatServiceStatus.DRAFT, chat_service_config_id=None)
                raise ValidateErrorException("AGENTS.md 已修改，服务已下线，请重新发布")
            if not published_hash:
                self.update(app.chat_service_config, agents_hash=current_hash)
        return str(root)

    def migrate_legacy_memory(self, app: ChatService) -> dict[str, Any]:
        """Selectively carry only the old debug summary into MEMORY.md once."""
        if not app.debug_conversation_id:
            return {"status": "no-op"}
        conversation = self.db.session.query(Conversation).filter(
            Conversation.id == app.debug_conversation_id,
        ).one_or_none()
        if not conversation or not conversation.summary:
            return {"status": "no-op"}
        return self.backend().migrate_legacy(app.id, conversation.summary)

    def clone_workspace(self, source_chat_service_id: UUID, target_chat_service_id: UUID) -> None:
        """Copy the two user-facing files without sharing an inode or lock."""
        source = _safe_path(_service_prefix(source_chat_service_id))
        target = _safe_path(_service_prefix(target_chat_service_id))
        target.mkdir(parents=True, exist_ok=True)
        for filename in (AGENTS_FILENAME, MEMORY_FILENAME):
            source_file = source / filename
            if source_file.is_file() and not source_file.is_symlink():
                _atomic_write(target / filename, source_file.read_text(encoding="utf-8"))
        if not (target / AGENTS_FILENAME).exists():
            _atomic_write(target / AGENTS_FILENAME, DEFAULT_AGENTS_MARKDOWN)
        if not (target / MEMORY_FILENAME).exists():
            _atomic_write(target / MEMORY_FILENAME, "# 长期记忆\n\n")

    def delete_workspace(self, chat_service_id: UUID) -> None:
        root = _safe_path(_service_prefix(chat_service_id))
        if root.exists():
            if root.is_symlink() or not root.is_dir():
                raise ValidateErrorException("对话服务工作区不是安全目录")
            shutil.rmtree(root)

    def read_agents(self, chat_service_id: UUID, account: Account, *, require_published: bool = False) -> str:
        app = self._chat_service(chat_service_id, account)
        self.ensure_workspace(app, require_published=require_published)
        return _read_text(_safe_path(f"{_service_prefix(app.id)}/{AGENTS_FILENAME}"))

    def update_agents(self, chat_service_id: UUID, content: str, account: Account) -> dict[str, Any]:
        app = self._chat_service(chat_service_id, account)
        if not isinstance(content, str) or len(content) > 100_000:
            raise ValidateErrorException("AGENTS.md 必须是不超过 100000 字符的文本")
        self.ensure_workspace(app)
        path = _safe_path(f"{_service_prefix(app.id)}/{AGENTS_FILENAME}")
        _atomic_write(path, content)
        draft = app.draft_chat_service_config
        self.update(draft, agents_hash=_hash(content), updated_at=datetime.now())
        if app.status == ChatServiceStatus.PUBLISHED:
            self.update(app, status=ChatServiceStatus.DRAFT, chat_service_config_id=None)
        return {"content": content, "content_hash": _hash(content), "requires_publish": True}

    def read_memory(self, chat_service_id: UUID, account: Account) -> dict[str, Any]:
        app = self._chat_service(chat_service_id, account)
        self.ensure_workspace(app)
        return self.backend().status(app.id)

    def update_memory(self, chat_service_id: UUID, content: str, account: Account, *, source: str = "user") -> dict[str, Any]:
        app = self._chat_service(chat_service_id, account)
        if not isinstance(content, str) or len(content) > MAX_MEMORY_CHARS:
            raise ValidateErrorException(f"MEMORY.md 必须是文本且不超过 {MAX_MEMORY_CHARS} 字符")
        self.ensure_workspace(app)
        backend = self.backend()
        path = backend._path(app.id)
        # Direct user edits are still atomic and create a recovery backup.
        current = backend.load(app.id)
        if current == content:
            return backend.status(app.id)
        backup_dir = path.parent / ".memory-backups"
        backup_dir.mkdir(exist_ok=True)
        (backup_dir / f"MEMORY-{datetime.now().strftime('%Y%m%d-%H%M%S-%f')}.md").write_text(current, encoding="utf-8")
        _atomic_write(path, content if content.endswith("\n") else content + "\n")
        row = backend._metadata(app.id)
        row.content_hash = _hash(_read_text(path))
        row.version += 1
        row.source = source
        row.last_operations = [{"action": "manual_edit", "source": source}]
        self.db.session.commit()
        return backend.status(app.id)

    def clear_memory(self, chat_service_id: UUID, account: Account) -> dict[str, Any]:
        app = self._chat_service(chat_service_id, account)
        self.ensure_workspace(app)
        return self.backend().clear(app.id)
