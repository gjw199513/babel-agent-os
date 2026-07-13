#!/usr/bin/env python
# -*- coding: utf-8 -*-
from dataclasses import dataclass
from difflib import unified_diff
import re
from typing import Optional
from uuid import UUID

from injector import inject
from sqlalchemy import desc, func

from internal.exception import ForbiddenException, NotFoundException, ValidateErrorException
from internal.lib.id_generator import uuid7
from internal.entity.chat_service_entity import ChatServiceConfigType, ChatServiceStatus
from internal.entity.workflow_entity import WorkflowStatus
from internal.model import Account, ChatService, ChatServiceConfig, ChatServiceConfigVersion, Prompt, PromptVersion, Workflow
from pkg.paginator import Paginator
from pkg.sqlalchemy import SQLAlchemy
from .base_service import BaseService


PROMPT_STATUSES = {"draft", "published", "archived"}


def _normalize_tags(tags: object) -> list[str]:
    if tags is None:
        return []
    if not isinstance(tags, list):
        raise ValidateErrorException("Prompt 标签必须是数组")
    normalized = []
    for tag in tags:
        if not isinstance(tag, str):
            continue
        value = tag.strip()
        if value and value not in normalized:
            normalized.append(value[:40])
    return normalized[:20]


def parse_markdown_sections(content: str) -> list[dict]:
    """按 Markdown 标题切分 Prompt，用于结构化 diff。"""
    sections: list[dict] = []
    current = {
        "key": "__root__",
        "title": "文档正文",
        "level": 0,
        "content": "",
    }
    heading_pattern = re.compile(r"^(#{1,6})\s+(.+?)\s*$")

    for line in (content or "").splitlines():
        match = heading_pattern.match(line)
        if match:
            if current["content"].strip() or current["key"] != "__root__":
                sections.append(current)
            title = match.group(2).strip()
            current = {
                "key": f"{len(sections)}:{match.group(1)}:{title}",
                "title": title,
                "level": len(match.group(1)),
                "content": line,
            }
        else:
            current["content"] = f"{current['content']}\n{line}" if current["content"] else line

    if current["content"].strip() or not sections:
        sections.append(current)
    return sections


def build_markdown_diff(from_content: str, to_content: str) -> dict:
    from_sections = parse_markdown_sections(from_content)
    to_sections = parse_markdown_sections(to_content)

    from_by_title = {f"{item['level']}:{item['title']}": item for item in from_sections}
    to_by_title = {f"{item['level']}:{item['title']}": item for item in to_sections}
    ordered_keys = []
    for item in from_sections + to_sections:
        key = f"{item['level']}:{item['title']}"
        if key not in ordered_keys:
            ordered_keys.append(key)

    blocks = []
    summary = {"added": 0, "removed": 0, "modified": 0, "unchanged": 0}
    for key in ordered_keys:
        before = from_by_title.get(key)
        after = to_by_title.get(key)
        if before and not after:
            status = "removed"
        elif after and not before:
            status = "added"
        elif before and after and before["content"] != after["content"]:
            status = "modified"
        else:
            status = "unchanged"
        summary[status] += 1
        before_content = before["content"] if before else ""
        after_content = after["content"] if after else ""
        blocks.append({
            "title": (after or before)["title"],
            "level": (after or before)["level"],
            "status": status,
            "before": before_content,
            "after": after_content,
            "diff": "\n".join(unified_diff(
                before_content.splitlines(),
                after_content.splitlines(),
                lineterm="",
            )),
        })
    return {"summary": summary, "blocks": blocks}


@inject
@dataclass
class PromptService(BaseService):
    db: SQLAlchemy

    def normalize_reference(self, reference: object, account: Account) -> tuple[dict, str]:
        """校验并解析 Prompt 引用，返回可保存的引用元数据和实际 Prompt 内容。"""
        disabled = {"enabled": False, "prompt_id": "", "version_id": ""}
        if not reference:
            return disabled, ""
        if not isinstance(reference, dict):
            raise ValidateErrorException("Prompt 引用格式错误")
        if reference.get("enabled") is False:
            return disabled, ""

        prompt_id = reference.get("prompt_id") or ""
        if not prompt_id:
            return disabled, ""
        try:
            prompt_uuid = UUID(str(prompt_id))
        except ValueError:
            raise ValidateErrorException("Prompt 引用ID必须是UUID")

        prompt = self.get_prompt(prompt_uuid, account)
        if prompt.status == "archived":
            raise ValidateErrorException("已归档的 Prompt 不能被引用")
        if not prompt.default_version_id:
            raise ValidateErrorException("Prompt 需要先提交版本后才能被引用")

        version_id = reference.get("version_id") or prompt.default_version_id
        try:
            version_uuid = UUID(str(version_id))
        except ValueError:
            raise ValidateErrorException("Prompt 版本ID必须是UUID")
        version = self._get_version(prompt.id, version_uuid, account)
        return {
            "enabled": True,
            "prompt_id": str(prompt.id),
            "version_id": str(version.id),
            "prompt_name": prompt.name,
            "version_number": version.version_number,
            "is_latest_default": version.id == prompt.default_version_id,
            "default_version_id": str(prompt.default_version_id),
        }, version.content

    def create_prompt(self, data: dict, account: Account) -> Prompt:
        name = data.get("name", "").strip()
        if not name:
            raise ValidateErrorException("Prompt 名称不能为空")
        self._check_duplicate_name(name, account)
        return self.create(Prompt, **{
            "account_id": account.id,
            "name": name,
            "description": data.get("description", "").strip(),
            "tags": _normalize_tags(data.get("tags")),
            "draft_content": data.get("draft_content", "") or "",
            "status": "draft",
        })

    def get_prompt(self, prompt_id: UUID, account: Account) -> Prompt:
        prompt = self.get(Prompt, prompt_id)
        if not prompt:
            raise NotFoundException("Prompt 不存在")
        if prompt.account_id != account.id:
            raise ForbiddenException("无权限访问该 Prompt")
        prompt.version_count = self._version_count(prompt.id)
        prompt.references = self.get_prompt_references(prompt.id, account)
        return prompt

    def update_prompt(self, prompt_id: UUID, account: Account, data: dict) -> Prompt:
        prompt = self.get_prompt(prompt_id, account)
        name = data.get("name", "").strip()
        if not name:
            raise ValidateErrorException("Prompt 名称不能为空")
        self._check_duplicate_name(name, account, prompt.id)
        status = data.get("status") or prompt.status
        if status not in PROMPT_STATUSES:
            raise ValidateErrorException("Prompt 状态只能是 draft、published 或 archived")
        self.update(prompt, **{
            "name": name,
            "description": data.get("description", "").strip(),
            "tags": _normalize_tags(data.get("tags")),
            "draft_content": data.get("draft_content", prompt.draft_content) or "",
            "status": status,
        })
        prompt.version_count = self._version_count(prompt.id)
        return prompt

    def archive_prompt(self, prompt_id: UUID, account: Account) -> Prompt:
        prompt = self.get_prompt(prompt_id, account)
        self.update(prompt, status="archived")
        return prompt

    def get_prompts_with_page(
        self,
        current_page: int,
        page_size: int,
        search_word: Optional[str],
        status: Optional[str],
        account: Account,
    ):
        paginator = Paginator(db=self.db)
        paginator.current_page = current_page
        paginator.page_size = page_size
        filters = [Prompt.account_id == account.id]
        if search_word:
            filters.append(Prompt.name.ilike(f"%{search_word}%"))
        if status:
            if status not in PROMPT_STATUSES:
                raise ValidateErrorException("Prompt 状态筛选值无效")
            filters.append(Prompt.status == status)
        prompts = paginator.paginate(
            self.db.session.query(Prompt).filter(*filters).order_by(desc("updated_at"))
        )
        counts = dict(
            self.db.session.query(PromptVersion.prompt_id, func.count(PromptVersion.id))
            .filter(PromptVersion.prompt_id.in_([item.id for item in prompts]))
            .group_by(PromptVersion.prompt_id)
            .all()
        ) if prompts else {}
        for prompt in prompts:
            prompt.version_count = counts.get(prompt.id, 0)
            prompt.references = self.get_prompt_references(prompt.id, account)
        return prompts, paginator

    def save_draft(self, prompt_id: UUID, account: Account, draft_content: str) -> Prompt:
        prompt = self.get_prompt(prompt_id, account)
        self.update(prompt, draft_content=draft_content or "", status="draft")
        prompt.version_count = self._version_count(prompt.id)
        return prompt

    def commit_version(self, prompt_id: UUID, account: Account, data: dict) -> PromptVersion:
        prompt = self.get_prompt(prompt_id, account)
        content = data.get("content")
        if content is None:
            content = prompt.draft_content
        commit_message = data.get("commit_message", "").strip()
        latest_number = self.db.session.query(func.max(PromptVersion.version_number)).filter(
            PromptVersion.prompt_id == prompt.id,
        ).scalar() or 0
        version_id = uuid7()
        version = PromptVersion(
            id=version_id,
            prompt_id=prompt.id,
            account_id=account.id,
            version_number=latest_number + 1,
            content=content or "",
            commit_message=commit_message,
            structure=parse_markdown_sections(content or ""),
        )
        set_default = data.get("set_default", True)
        with self.db.auto_commit():
            self.db.session.add(version)
            if set_default or not prompt.default_version_id:
                prompt.default_version_id = version_id
            prompt.status = "draft"
        version.default_version_id = prompt.default_version_id
        return version

    def get_versions(self, prompt_id: UUID, account: Account) -> list[PromptVersion]:
        prompt = self.get_prompt(prompt_id, account)
        versions = self.db.session.query(PromptVersion).filter(
            PromptVersion.prompt_id == prompt.id,
            PromptVersion.account_id == account.id,
        ).order_by(desc(PromptVersion.version_number)).all()
        for version in versions:
            version.default_version_id = prompt.default_version_id
        return versions

    def set_default_version(self, prompt_id: UUID, version_id: UUID, account: Account) -> Prompt:
        prompt = self.get_prompt(prompt_id, account)
        version = self._get_version(prompt.id, version_id, account)
        self.update(prompt, default_version_id=version.id)
        prompt.version_count = self._version_count(prompt.id)
        return prompt

    def diff_versions(self, prompt_id: UUID, from_version_id: UUID, to_version_id: UUID, account: Account) -> dict:
        prompt = self.get_prompt(prompt_id, account)
        from_version = self._get_version(prompt.id, from_version_id, account)
        to_version = self._get_version(prompt.id, to_version_id, account)
        return {
            "from_version": self._version_meta(from_version, prompt.default_version_id),
            "to_version": self._version_meta(to_version, prompt.default_version_id),
            **build_markdown_diff(from_version.content, to_version.content),
        }

    def get_prompt_references(self, prompt_id: UUID, account: Account) -> list[dict]:
        references: list[dict] = []
        prompt_id_text = str(prompt_id)

        apps = self.db.session.query(ChatService, ChatServiceConfigVersion).join(
            ChatServiceConfigVersion,
            ChatServiceConfigVersion.chat_service_id == ChatService.id,
        ).filter(
            ChatService.account_id == account.id,
            ChatServiceConfigVersion.config_type == ChatServiceConfigType.DRAFT,
        ).all()
        for app, config in apps:
            reference = config.prompt_reference or {}
            if reference.get("enabled") and reference.get("prompt_id") == prompt_id_text:
                references.append({
                    "type": "app",
                    "scope": "draft",
                    "id": str(app.id),
                    "name": app.name,
                    "status": app.status,
                    "version_id": reference.get("version_id", ""),
                    "version_number": reference.get("version_number", 0),
                    "is_latest_default": reference.get("is_latest_default", True),
                })

        published_apps = self.db.session.query(ChatService, ChatServiceConfig).join(
            ChatServiceConfig,
            ChatServiceConfig.chat_service_id == ChatService.id,
        ).filter(
            ChatService.account_id == account.id,
            ChatService.status == ChatServiceStatus.PUBLISHED,
        ).all()
        for app, config in published_apps:
            reference = config.prompt_reference or {}
            if reference.get("enabled") and reference.get("prompt_id") == prompt_id_text:
                references.append({
                    "type": "app",
                    "scope": "published",
                    "id": str(app.id),
                    "name": app.name,
                    "status": app.status,
                    "version_id": reference.get("version_id", ""),
                    "version_number": reference.get("version_number", 0),
                    "is_latest_default": reference.get("is_latest_default", True),
                })

        workflows = self.db.session.query(Workflow).filter(Workflow.account_id == account.id).all()
        for workflow in workflows:
            references.extend(self._collect_workflow_references(
                workflow,
                workflow.draft_graph or {},
                "draft",
                prompt_id_text,
            ))
            if workflow.status == WorkflowStatus.PUBLISHED:
                references.extend(self._collect_workflow_references(
                    workflow,
                    workflow.graph or {},
                    "published",
                    prompt_id_text,
                ))
        return references

    @staticmethod
    def _collect_workflow_references(workflow: Workflow, graph: dict, scope: str, prompt_id: str) -> list[dict]:
        references = []
        for node in graph.get("nodes", []) if isinstance(graph, dict) else []:
            reference = node.get("prompt_reference", {}) if isinstance(node, dict) else {}
            if reference.get("enabled") and reference.get("prompt_id") == prompt_id:
                references.append({
                    "type": "workflow",
                    "scope": scope,
                    "id": str(workflow.id),
                    "name": workflow.name,
                    "status": workflow.status,
                    "node_id": str(node.get("id", "")),
                    "node_title": node.get("title", ""),
                    "version_id": reference.get("version_id", ""),
                    "version_number": reference.get("version_number", 0),
                    "is_latest_default": reference.get("is_latest_default", True),
                })
        return references

    def _get_version(self, prompt_id: UUID, version_id: UUID, account: Account) -> PromptVersion:
        version = self.db.session.query(PromptVersion).filter(
            PromptVersion.id == version_id,
            PromptVersion.prompt_id == prompt_id,
            PromptVersion.account_id == account.id,
        ).one_or_none()
        if not version:
            raise NotFoundException("Prompt 版本不存在")
        return version

    def _version_meta(self, version: PromptVersion, default_version_id: UUID | None) -> dict:
        return {
            "id": version.id,
            "version_number": version.version_number,
            "commit_message": version.commit_message,
            "is_default": version.id == default_version_id,
        }

    def _version_count(self, prompt_id: UUID) -> int:
        return self.db.session.query(PromptVersion).filter(PromptVersion.prompt_id == prompt_id).count()

    def _check_duplicate_name(self, name: str, account: Account, prompt_id: UUID | None = None) -> None:
        query = self.db.session.query(Prompt).filter(
            Prompt.account_id == account.id,
            Prompt.name == name,
        )
        if prompt_id:
            query = query.filter(Prompt.id != prompt_id)
        if query.one_or_none():
            raise ValidateErrorException(f"已存在同名 Prompt [{name}]")
