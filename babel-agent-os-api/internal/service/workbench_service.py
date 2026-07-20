#!/usr/bin/env python
# -*- coding: utf-8 -*-
# pyright: reportArgumentType=false, reportAttributeAccessIssue=false, reportCallIssue=false, reportGeneralTypeIssues=false, reportReturnType=false
"""首页工作台服务：项目、收藏、资产搜索和按类型隔离的标签。"""
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from injector import inject
from sqlalchemy import delete, func, or_, select

from internal.exception import NotFoundException, ValidateErrorException
from internal.model import (
    Account,
    ChatService,
    Dataset,
    ToolProvider,
    MultiAgentOrchestration,
    Prompt,
    Skill,
    SolutionAsset,
    StructuredService,
    UserDataAsset,
    Workflow,
    WorkbenchCategory,
    WorkbenchCategoryAsset,
    WorkbenchFavorite,
    WorkbenchProject,
    WorkbenchProjectAsset,
)
from pkg.sqlalchemy import SQLAlchemy


OWNER_TYPE = "account"
CATEGORY_ASSET_TYPE_ALIASES: dict[str, tuple[str, ...]] = {
    "tool": ("tool_provider",),
}

# Project pages are an operational entry point, not a raw creation log. Put
# assets people run first and supporting configuration last. ``sort_order``
# remains the stable order within the same tier.
PROJECT_ASSET_TYPE_PRIORITY: dict[str, int] = {
    "chat_service": 0,
    "structured_service": 1,
    "skill": 2,
    "workflow": 3,
    "multi_agent": 4,
    "data_asset": 5,
    "dataset": 6,
    "solution_asset": 7,
    "tool_provider": 8,
    "prompt": 9,
}


def _route(path: str, asset_id: UUID) -> str:
    return path.format(asset_id=str(asset_id))


ASSET_REGISTRY: dict[str, dict[str, Any]] = {
    "chat_service": {
        "model": ChatService,
        "label": "对话式服务",
        "icon": "icon-message",
        "route": "/space/chat-services/{asset_id}",
    },
    "structured_service": {
        "model": StructuredService,
        "label": "结构化服务",
        "icon": "icon-chat-service",
        "route": "/space/structured-services/{asset_id}",
    },
    "workflow": {
        "model": Workflow,
        "label": "工作流",
        "icon": "icon-branch",
        "route": "/space/workflows/{asset_id}",
    },
    "multi_agent": {
        "model": MultiAgentOrchestration,
        "label": "多 Agent",
        "icon": "icon-mind-mapping",
        "route": "/space/agent-orchestration/{asset_id}",
    },
    "prompt": {
        "model": Prompt,
        "label": "Prompt",
        "icon": "icon-edit",
        "route": "/prompts/{asset_id}",
    },
    "skill": {
        "model": Skill,
        "label": "Skill",
        "icon": "icon-code",
        "route": "/skills/{asset_id}",
    },
    "dataset": {
        "model": Dataset,
        "label": "知识库",
        "icon": "icon-bookmark",
        "route": "/space/datasets/{asset_id}/documents",
    },
    "data_asset": {
        "model": UserDataAsset,
        "label": "数据资产",
        "icon": "icon-storage",
        "route": "/space/data-assets/{asset_id}",
    },
    "tool_provider": {
        "model": ToolProvider,
        "label": "工具提供者",
        "icon": "icon-settings",
        "route": "/space/tools?provider_id={asset_id}",
    },
    "solution_asset": {
        "model": SolutionAsset,
        "label": "解决方案资产",
        "icon": "icon-folder",
        "route": "/space/assets/{asset_id}",
    },
}


@inject
@dataclass
class WorkbenchService:
    db: SQLAlchemy

    def list_projects(self, account: Account) -> list[dict[str, Any]]:
        projects = self.db.session.execute(
            select(WorkbenchProject)
            .where(
                WorkbenchProject.owner_type == OWNER_TYPE,
                WorkbenchProject.owner_id == account.id,
                WorkbenchProject.status == "active",
            )
            .order_by(WorkbenchProject.updated_at.desc())
        ).scalars().all()
        return [self._project_dict(project, include_assets=False) for project in projects]

    def create_project(self, account: Account, payload: dict[str, Any]) -> dict[str, Any]:
        name = str(payload.get("name") or "").strip()
        if not name:
            raise ValidateErrorException("项目名称不能为空")
        if len(name) > 255:
            raise ValidateErrorException("项目名称不能超过255个字符")
        with self.db.auto_commit():
            project = WorkbenchProject(
                owner_type=OWNER_TYPE,
                owner_id=account.id,
                name=name,
                description=str(payload.get("description") or "").strip()[:2000],
                icon=str(payload.get("icon") or "icon-folder")[:255],
                color=str(payload.get("color") or "#4F46E5")[:32],
                cover_file_id=self._uuid_or_none(payload.get("cover_file_id")),
            )
            self.db.session.add(project)
            self.db.session.flush()
        return self._project_dict(project, include_assets=True)

    def get_project(self, project_id: UUID, account: Account) -> dict[str, Any]:
        return self._project_dict(self._get_project(project_id, account), include_assets=True)

    def update_project(self, project_id: UUID, account: Account, payload: dict[str, Any]) -> dict[str, Any]:
        project = self._get_project(project_id, account)
        with self.db.auto_commit():
            for field in ("name", "description", "icon", "color"):
                if field not in payload:
                    continue
                value = str(payload.get(field) or "").strip()
                if field == "name" and not value:
                    raise ValidateErrorException("项目名称不能为空")
                setattr(project, field, value[:2000] if field == "description" else value[:255])
            if "cover_file_id" in payload:
                project.cover_file_id = self._uuid_or_none(payload.get("cover_file_id"))
        return self._project_dict(project, include_assets=True)

    def archive_project(self, project_id: UUID, account: Account) -> None:
        project = self._get_project(project_id, account)
        with self.db.auto_commit():
            project.status = "archived"

    def pin_project(self, project_id: UUID, account: Account) -> dict[str, Any]:
        """Move a project to the front of the workbench list.

        Projects are ordered by ``updated_at``. Touching that existing order
        field keeps pinning persistent without introducing a second ordering
        model: every pin operation becomes the newest item, so the last
        project pinned is shown first.
        """
        project = self._get_project(project_id, account)
        with self.db.auto_commit():
            project.updated_at = datetime.now()
        return self._project_dict(project, include_assets=True)

    def replace_project_assets(
        self,
        project_id: UUID,
        account: Account,
        references: list[dict[str, Any]],
    ) -> dict[str, Any]:
        project = self._get_project(project_id, account)
        normalized: list[dict[str, Any]] = []
        seen: set[tuple[str, UUID]] = set()
        for index, reference in enumerate(references or []):
            asset_type = str(reference.get("asset_type") or "").strip()
            asset_id = self._uuid_or_none(reference.get("asset_id"))
            if asset_type not in ASSET_REGISTRY or asset_id is None:
                raise ValidateErrorException("项目资产引用格式无效")
            key = (asset_type, asset_id)
            if key in seen:
                continue
            self._get_asset(asset_type, asset_id, account)
            seen.add(key)
            normalized.append({
                "asset_type": asset_type,
                "asset_id": asset_id,
                "role": str(reference.get("role") or "reference")[:32],
                "sort_order": self._int_or_default(reference.get("sort_order"), index),
            })

        with self.db.auto_commit():
            self.db.session.execute(
                delete(WorkbenchProjectAsset).where(WorkbenchProjectAsset.project_id == project.id)
            )
            for item in normalized:
                self.db.session.add(WorkbenchProjectAsset(project_id=project.id, **item))
        return self._project_dict(project, include_assets=True)

    def search_assets(
        self,
        account: Account,
        search_word: str = "",
        asset_type: str = "",
        limit: int = 200,
    ) -> list[dict[str, Any]]:
        search_word = str(search_word or "").strip()
        limit = max(1, min(int(limit or 200), 500))
        registry = (
            {asset_type: ASSET_REGISTRY[asset_type]}
            if asset_type in ASSET_REGISTRY
            else ASSET_REGISTRY
        )
        assets: list[dict[str, Any]] = []
        for current_type, metadata in registry.items():
            model = metadata["model"]
            name_column = self._name_column(model)
            description_column = getattr(model, "description", None)
            conditions = [model.account_id == account.id]
            if search_word:
                needle = f"%{search_word}%"
                conditions.append(
                    or_(
                        name_column.ilike(needle),
                        description_column.ilike(needle) if description_column is not None else name_column.ilike(needle),
                    )
                )
            rows = self.db.session.execute(
                select(model).where(*conditions).order_by(model.updated_at.desc()).limit(limit)
            ).scalars().all()
            assets.extend(self._asset_dict(current_type, row) for row in rows)
        assets.sort(key=lambda item: item.get("updated_at", 0), reverse=True)
        return assets[:limit]

    def list_favorites(self, account: Account) -> list[dict[str, Any]]:
        rows = self.db.session.execute(
            select(WorkbenchFavorite)
            .where(
                WorkbenchFavorite.owner_type == OWNER_TYPE,
                WorkbenchFavorite.owner_id == account.id,
            )
            .order_by(WorkbenchFavorite.created_at.desc())
        ).scalars().all()
        result = []
        for row in rows:
            asset = self._get_asset_optional(row.asset_type, row.asset_id, account)
            if asset is not None:
                result.append(self._asset_dict(row.asset_type, asset))
        return result

    def set_favorite(self, account: Account, asset_type: str, asset_id: UUID, pinned: bool) -> list[dict[str, Any]]:
        self._get_asset(asset_type, asset_id, account)
        existing = self.db.session.execute(
            select(WorkbenchFavorite).where(
                WorkbenchFavorite.owner_type == OWNER_TYPE,
                WorkbenchFavorite.owner_id == account.id,
                WorkbenchFavorite.asset_type == asset_type,
                WorkbenchFavorite.asset_id == asset_id,
            )
        ).scalar_one_or_none()
        with self.db.auto_commit():
            if pinned and existing is None:
                self.db.session.add(WorkbenchFavorite(
                    owner_type=OWNER_TYPE,
                    owner_id=account.id,
                    asset_type=asset_type,
                    asset_id=asset_id,
                ))
            elif not pinned and existing is not None:
                self.db.session.delete(existing)
        return self.list_favorites(account)

    def remove_favorite(self, account: Account, asset_type: str, asset_id: UUID) -> list[dict[str, Any]]:
        """取消收藏即物理删除收藏行，不保留软删除状态。"""
        existing = self.db.session.execute(
            select(WorkbenchFavorite).where(
                WorkbenchFavorite.owner_type == OWNER_TYPE,
                WorkbenchFavorite.owner_id == account.id,
                WorkbenchFavorite.asset_type == asset_type,
                WorkbenchFavorite.asset_id == asset_id,
            )
        ).scalar_one_or_none()
        if existing is not None:
            with self.db.auto_commit():
                self.db.session.delete(existing)
        return self.list_favorites(account)

    def list_categories(self, account: Account, asset_type: str) -> list[dict[str, Any]]:
        self._assert_category_asset_type(asset_type)
        rows = self.db.session.execute(
            select(WorkbenchCategory)
            .where(
                WorkbenchCategory.owner_type == OWNER_TYPE,
                WorkbenchCategory.owner_id == account.id,
                WorkbenchCategory.asset_type == asset_type,
            )
            .order_by(WorkbenchCategory.sort_order.asc(), WorkbenchCategory.name.asc())
        ).scalars().all()
        return [self._category_dict(row) for row in rows]

    def create_category(self, account: Account, asset_type: str, payload: dict[str, Any]) -> dict[str, Any]:
        self._assert_category_asset_type(asset_type)
        name = str(payload.get("name") or "").strip()
        if not name or len(name) > 100:
            raise ValidateErrorException("分类名称不能为空且不能超过100个字符")
        exists = self.db.session.execute(
            select(WorkbenchCategory).where(
                WorkbenchCategory.owner_type == OWNER_TYPE,
                WorkbenchCategory.owner_id == account.id,
                WorkbenchCategory.asset_type == asset_type,
                func.lower(WorkbenchCategory.name) == name.lower(),
            )
        ).scalar_one_or_none()
        if exists:
            raise ValidateErrorException("该分类已经存在")
        with self.db.auto_commit():
            category = WorkbenchCategory(
                owner_type=OWNER_TYPE,
                owner_id=account.id,
                asset_type=asset_type,
                name=name,
                sort_order=len(self.list_categories(account, asset_type)),
            )
            self.db.session.add(category)
            self.db.session.flush()
        return self._category_dict(category)

    def update_category(self, category_id: UUID, account: Account, payload: dict[str, Any]) -> dict[str, Any]:
        category = self._get_category(category_id, account)
        name = str(payload.get("name") or "").strip()
        if not name or len(name) > 100:
            raise ValidateErrorException("分类名称不能为空且不能超过100个字符")
        duplicate = self.db.session.execute(
            select(WorkbenchCategory).where(
                WorkbenchCategory.owner_type == OWNER_TYPE,
                WorkbenchCategory.owner_id == account.id,
                WorkbenchCategory.asset_type == category.asset_type,
                WorkbenchCategory.id != category.id,
                func.lower(WorkbenchCategory.name) == name.lower(),
            )
        ).scalar_one_or_none()
        if duplicate:
            raise ValidateErrorException("该分类已经存在")
        with self.db.auto_commit():
            category.name = name
            if "sort_order" in payload:
                category.sort_order = self._int_or_default(payload.get("sort_order"), 0, minimum=0)
        return self._category_dict(category)

    def delete_category(self, category_id: UUID, account: Account) -> None:
        category = self._get_category(category_id, account)
        with self.db.auto_commit():
            self.db.session.execute(delete(WorkbenchCategoryAsset).where(WorkbenchCategoryAsset.category_id == category.id))
            self.db.session.delete(category)

    def replace_category_assets(
        self,
        category_id: UUID,
        account: Account,
        assets: list[Any],
    ) -> dict[str, Any]:
        category = self._get_category(category_id, account)
        normalized: list[tuple[str, UUID]] = []
        for value in assets or []:
            current_asset_type = category.asset_type
            raw_asset_id = value
            if isinstance(value, dict):
                current_asset_type = str(value.get("asset_type") or current_asset_type).strip()
                raw_asset_id = value.get("asset_id")
            if category.asset_type in CATEGORY_ASSET_TYPE_ALIASES:
                if current_asset_type not in CATEGORY_ASSET_TYPE_ALIASES[category.asset_type]:
                    raise ValidateErrorException("工具分类只支持 API 工具或 MCP 工具")
            elif current_asset_type != category.asset_type:
                raise ValidateErrorException("分类资产类型不匹配")
            asset_id = self._uuid_or_none(raw_asset_id)
            if asset_id is None:
                raise ValidateErrorException("分类资产 ID 无效")
            self._get_asset(current_asset_type, asset_id, account)
            key = (current_asset_type, asset_id)
            if key not in normalized:
                normalized.append(key)
        with self.db.auto_commit():
            self.db.session.execute(delete(WorkbenchCategoryAsset).where(WorkbenchCategoryAsset.category_id == category.id))
            for asset_type, asset_id in normalized:
                self.db.session.add(WorkbenchCategoryAsset(
                    category_id=category.id,
                    asset_type=asset_type,
                    asset_id=asset_id,
                ))
        return self._category_dict(category)

    def _get_project(self, project_id: UUID, account: Account) -> WorkbenchProject:
        project = self.db.session.execute(
            select(WorkbenchProject).where(
                WorkbenchProject.id == project_id,
                WorkbenchProject.owner_type == OWNER_TYPE,
                WorkbenchProject.owner_id == account.id,
                WorkbenchProject.status == "active",
            )
        ).scalar_one_or_none()
        if project is None:
            raise NotFoundException("项目不存在")
        return project

    def _get_category(self, category_id: UUID, account: Account) -> WorkbenchCategory:
        category = self.db.session.execute(
            select(WorkbenchCategory).where(
                WorkbenchCategory.id == category_id,
                WorkbenchCategory.owner_type == OWNER_TYPE,
                WorkbenchCategory.owner_id == account.id,
            )
        ).scalar_one_or_none()
        if category is None:
            raise NotFoundException("分类不存在")
        return category

    def _get_asset(self, asset_type: str, asset_id: UUID, account: Account):
        self._assert_asset_type(asset_type)
        model = ASSET_REGISTRY[asset_type]["model"]
        asset = self.db.session.execute(
            select(model).where(model.id == asset_id, model.account_id == account.id)
        ).scalar_one_or_none()
        if asset is None:
            raise NotFoundException("资产不存在或无权访问")
        return asset

    def _get_asset_optional(self, asset_type: str, asset_id: UUID, account: Account):
        try:
            return self._get_asset(asset_type, asset_id, account)
        except (NotFoundException, ValidateErrorException):
            return None

    def _project_dict(self, project: WorkbenchProject, include_assets: bool) -> dict[str, Any]:
        data = {
            "id": str(project.id),
            "name": project.name,
            "description": project.description,
            "status": project.status,
            "icon": project.icon,
            "color": project.color,
            "cover_file_id": str(project.cover_file_id) if project.cover_file_id else None,
            "updated_at": int(project.updated_at.timestamp()) if project.updated_at else 0,
            "created_at": int(project.created_at.timestamp()) if project.created_at else 0,
        }
        rows = self.db.session.execute(
            select(WorkbenchProjectAsset)
            .where(WorkbenchProjectAsset.project_id == project.id)
            .order_by(WorkbenchProjectAsset.sort_order.asc(), WorkbenchProjectAsset.created_at.asc())
        ).scalars().all()
        rows.sort(key=self._project_asset_sort_key)
        data["asset_count"] = len(rows)
        if include_assets:
            data["assets"] = [self._reference_dict(row, project.owner_id) for row in rows]
        return data

    def _reference_dict(self, row: WorkbenchProjectAsset, owner_id: UUID) -> dict[str, Any]:
        metadata = ASSET_REGISTRY.get(row.asset_type)
        if not metadata:
            return {
                "id": str(row.id),
                "asset_type": row.asset_type,
                "asset_id": str(row.asset_id),
                "name": "未知资产",
                "description": "",
                "icon": "icon-question-circle",
                "type_label": row.asset_type,
                "href": "",
                "available": False,
                "role": row.role,
                "sort_order": row.sort_order,
            }
        asset = self.db.session.execute(
            select(metadata["model"]).where(
                metadata["model"].id == row.asset_id,
                metadata["model"].account_id == owner_id,
            )
        ).scalar_one_or_none()
        if asset is None:
            return {
                "id": str(row.id),
                "asset_type": row.asset_type,
                "asset_id": str(row.asset_id),
                "name": "资产已不可用",
                "description": "原资产已删除或无权访问",
                "icon": metadata["icon"],
                "type_label": metadata["label"],
                "href": "",
                "available": False,
                "role": row.role,
                "sort_order": row.sort_order,
            }
        return {
            **self._asset_dict(row.asset_type, asset),
            "id": str(row.id),
            "role": row.role,
            "sort_order": row.sort_order,
            "available": True,
        }

    def _asset_dict(self, asset_type: str, asset: Any) -> dict[str, Any]:
        metadata = ASSET_REGISTRY[asset_type]
        name = getattr(asset, "name", None) or getattr(asset, "display_name", None) or str(asset.id)
        description = str(getattr(asset, "description", "") or "")
        icon = str(getattr(asset, "icon", "") or metadata["icon"])
        status = str(getattr(asset, "status", "active") or "active")
        updated_at = getattr(asset, "updated_at", None)
        payload = {
            "asset_type": asset_type,
            "asset_id": str(asset.id),
            "name": name,
            "description": description,
            "icon": icon,
            "type_label": metadata["label"],
            "status": status,
            "href": _route(metadata["route"], asset.id),
            "updated_at": int(updated_at.timestamp()) if updated_at else 0,
        }
        # Solution packages keep their manifest, acceptance gates and artifact
        # associations in metadata so the project API can render/package them
        # without a second private endpoint.
        if asset_type == "solution_asset":
            payload["package_metadata"] = dict(getattr(asset, "asset_metadata", {}) or {})
        return payload

    def _category_dict(self, category: WorkbenchCategory) -> dict[str, Any]:
        refs = self._category_asset_refs(category.id)
        return {
            "id": str(category.id),
            "asset_type": category.asset_type,
            "name": category.name,
            "sort_order": category.sort_order,
            "asset_ids": [str(asset_id) for _, asset_id in refs],
            "asset_refs": [
                {"asset_type": asset_type, "asset_id": str(asset_id)}
                for asset_type, asset_id in refs
            ],
        }

    def _category_asset_refs(self, category_id: UUID) -> list[tuple[str, UUID]]:
        return self.db.session.execute(
            select(WorkbenchCategoryAsset.asset_type, WorkbenchCategoryAsset.asset_id)
            .where(WorkbenchCategoryAsset.category_id == category_id)
            .order_by(WorkbenchCategoryAsset.created_at.asc())
        ).all()

    def _category_asset_ids(self, category_id: UUID) -> list[UUID]:
        return [asset_id for _, asset_id in self._category_asset_refs(category_id)]

    @staticmethod
    def _name_column(model):
        name_column = getattr(model, "name", None)
        if name_column is not None:
            return name_column
        return getattr(model, "display_name")

    @staticmethod
    def _project_asset_sort_key(reference: WorkbenchProjectAsset) -> tuple[int, int, datetime]:
        """Keep runnable project entry points ahead of supporting assets."""
        return (
            PROJECT_ASSET_TYPE_PRIORITY.get(reference.asset_type, 99),
            reference.sort_order,
            reference.created_at,
        )

    @staticmethod
    def _assert_asset_type(asset_type: str) -> None:
        if asset_type not in ASSET_REGISTRY:
            raise ValidateErrorException("暂不支持该资产类型")

    @staticmethod
    def _assert_category_asset_type(asset_type: str) -> None:
        if asset_type not in ASSET_REGISTRY and asset_type not in CATEGORY_ASSET_TYPE_ALIASES:
            raise ValidateErrorException("暂不支持该资产类型")

    @staticmethod
    def _uuid_or_none(value: Any) -> UUID | None:
        if not value:
            return None
        try:
            return value if isinstance(value, UUID) else UUID(str(value))
        except (ValueError, TypeError, AttributeError):
            return None

    @staticmethod
    def _int_or_default(value: Any, default: int, minimum: int | None = None) -> int:
        if value is None or value == "":
            result = default
        else:
            try:
                result = int(value)
            except (ValueError, TypeError):
                raise ValidateErrorException("排序值必须是整数")
        return max(result, minimum) if minimum is not None else result
