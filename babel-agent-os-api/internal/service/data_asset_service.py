#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""用户数据资产服务：隔离元数据、动态业务表与受控管理操作。"""
from dataclasses import dataclass
from datetime import date, datetime, time
from decimal import Decimal
import json
import re
from typing import Any
from uuid import UUID

from injector import inject
from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    DateTime,
    Float,
    Integer,
    MetaData,
    Numeric,
    String,
    Table,
    Text,
    delete,
    func,
    select,
    text,
    update,
)
from sqlalchemy.sql.sqltypes import JSON

from internal.exception import ForbiddenException, NotFoundException, ValidateErrorException
from internal.model import Account, UserDataAsset, UserDataAssetAudit, Workflow
from internal.lib.id_generator import uuid7
from pkg.sqlalchemy import SQLAlchemy


LOGICAL_TYPES = {
    "string", "text", "integer", "decimal", "float", "boolean",
    "date", "time", "datetime", "json",
}
_FIELD_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,63}$")
_TABLE_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,63}$")
_RESERVED_FIELDS = {"_id", "_source_workflow_id", "_source_run_id", "_created_at", "_updated_at", "_version"}


def _json_value(value: Any) -> Any:
    if isinstance(value, (datetime, date, time)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    return value


def _physical_type(logical_type: str):
    return {
        "string": String(255),
        "text": Text(),
        "integer": BigInteger(),
        "decimal": Numeric(18, 6),
        "float": Float(),
        "boolean": Boolean(),
        "date": String(32),
        "time": String(32),
        "datetime": DateTime(),
        "json": JSON(),
    }[logical_type]


@inject
@dataclass
class DataAssetService:
    db: SQLAlchemy

    def list_assets(self, account: Account) -> list[dict[str, Any]]:
        assets = self.db.session.execute(
            select(UserDataAsset).where(
                UserDataAsset.account_id == account.id,
                UserDataAsset.status == "active",
            ).order_by(UserDataAsset.created_at.desc())
        ).scalars().all()
        return [self._asset_dict(asset) for asset in assets]

    def get_asset(self, asset_id: UUID, account: Account) -> UserDataAsset:
        asset = self.db.session.get(UserDataAsset, asset_id)
        if not asset:
            raise NotFoundException("数据表不存在")
        if asset.account_id != account.id:
            raise ForbiddenException("无权访问该数据表")
        if asset.status != "active":
            raise NotFoundException("数据表已不可用")
        return asset

    def get_asset_by_name(self, name: str, account: Account) -> UserDataAsset:
        asset = self.db.session.execute(select(UserDataAsset).where(
            UserDataAsset.account_id == account.id,
            UserDataAsset.name == str(name or "").strip(),
            UserDataAsset.status == "active",
        )).scalar_one_or_none()
        if not asset:
            raise NotFoundException("数据表不存在")
        return asset

    def query_rows_by_name(self, name: str, account: Account, filters: dict[str, Any] | None = None, limit: int = 50) -> dict[str, Any]:
        asset = self.get_asset_by_name(name, account)
        table = self._load_table(asset)
        query = select(table).order_by(table.c._created_at.desc()).limit(max(1, min(int(limit or 50), 100)))
        for field_name, value in (filters or {}).items():
            if field_name not in {item["name"] for item in asset.schema}:
                raise ValidateErrorException(f"筛选字段未登记: {field_name}")
            query = query.where(table.c[field_name] == self._coerce_value(next(item["type"] for item in asset.schema if item["name"] == field_name), value, field_name))
        rows = self.db.session.execute(query).mappings().all()
        return {"asset": self._asset_dict(asset), "rows": [self._row_dict(row) for row in rows]}

    def get_references(self, asset_id: UUID, account: Account, field_name: str = "") -> list[dict[str, str]]:
        asset = self.get_asset(asset_id, account)
        needle = asset.name
        if field_name:
            needle = f"{asset.name}"
        references = []
        workflows = self.db.session.execute(select(Workflow).where(Workflow.account_id == account.id)).scalars().all()
        for workflow in workflows:
            graph_text = json.dumps({"graph": workflow.graph, "draft_graph": workflow.draft_graph}, ensure_ascii=False)
            if needle in graph_text and (not field_name or field_name in graph_text):
                references.append({"id": str(workflow.id), "name": workflow.name, "status": str(workflow.status)})
        return references

    def append_rows(
        self,
        account: Account,
        table_name: str,
        schema: list[dict[str, Any]] | None,
        rows: list[dict[str, Any]],
        source_workflow_id: UUID | None = None,
        source_run_id: UUID | None = None,
        idempotency_key: str = "",
    ) -> dict[str, Any]:
        table_name = str(table_name or "").strip()
        if not table_name or len(table_name) > 255:
            raise ValidateErrorException("数据表名称不能为空且不能超过255个字符")
        if not isinstance(rows, list) or not rows or len(rows) > 500:
            raise ValidateErrorException("追加记录必须是1-500条对象")
        asset = self.db.session.execute(
            select(UserDataAsset).where(UserDataAsset.account_id == account.id, UserDataAsset.name == table_name)
        ).scalar_one_or_none()
        if asset is None:
            normalized_schema = self._normalize_schema(schema or self._schema_from_rows(rows))
            asset = self._create_asset(account, table_name, normalized_schema)
        elif schema:
            self._assert_schema_compatible(asset, self._normalize_schema(schema))

        table = self._load_table(asset)
        inserted = []
        with self.db.auto_commit():
            for raw in rows:
                row = self._validate_row(asset, raw)
                row_id = str(uuid7())
                values = {
                    "_id": row_id,
                    "_source_workflow_id": str(source_workflow_id) if source_workflow_id else None,
                    "_source_run_id": str(source_run_id) if source_run_id else None,
                    "_created_at": datetime.now(),
                    "_updated_at": datetime.now(),
                    "_version": 1,
                    **row,
                }
                self.db.session.execute(table.insert().values(**values))
                self.db.session.add(UserDataAssetAudit(
                    asset_id=asset.id,
                    account_id=account.id,
                    row_id=row_id,
                    action="append",
                    source="workflow" if source_workflow_id else "management",
                    source_workflow_id=source_workflow_id,
                    source_run_id=source_run_id,
                    # 审计表使用 JSON，Decimal/datetime 等数据库值必须先转为可序列化表示。
                    after_data={key: _json_value(value) for key, value in row.items()},
                ))
                inserted.append({"_id": row_id, **{k: _json_value(v) for k, v in row.items()}})
        return {"asset": self._asset_dict(asset), "inserted": inserted, "idempotency_key": idempotency_key}

    def get_rows(self, asset_id: UUID, account: Account, page: int = 1, page_size: int = 20) -> dict[str, Any]:
        asset = self.get_asset(asset_id, account)
        page = max(1, min(int(page or 1), 9999))
        page_size = max(1, min(int(page_size or 20), 100))
        table = self._load_table(asset)
        total = self.db.session.execute(select(func.count()).select_from(table)).scalar_one()
        rows = self.db.session.execute(
            select(table).order_by(table.c._created_at.desc()).limit(page_size).offset((page - 1) * page_size)
        ).mappings().all()
        return {
            "columns": asset.schema,
            "rows": [self._row_dict(row) for row in rows],
            "paginator": {"current_page": page, "page_size": page_size, "total_record": total,
                          "total_page": (total + page_size - 1) // page_size},
        }

    def create_row(self, asset_id: UUID, account: Account, data: dict[str, Any]) -> dict[str, Any]:
        result = self.append_rows(account, self.get_asset(asset_id, account).name, None, [data])
        return result["inserted"][0]

    def update_row(self, asset_id: UUID, row_id: str, account: Account, data: dict[str, Any], version: int | None = None) -> dict[str, Any]:
        asset = self.get_asset(asset_id, account)
        table = self._load_table(asset)
        existing = self.db.session.execute(select(table).where(table.c._id == row_id)).mappings().one_or_none()
        if not existing:
            raise NotFoundException("数据记录不存在")
        if version is not None and int(existing["_version"] or 1) != int(version):
            raise ValidateErrorException("数据记录已被其他操作修改，请刷新后重试")
        patch = self._validate_row(asset, data, partial=True)
        updated = dict(existing)
        updated.update(patch)
        updated["_version"] = int(existing["_version"] or 1) + 1
        updated["_updated_at"] = datetime.now()
        with self.db.auto_commit():
            self.db.session.execute(
                update(table).where(table.c._id == row_id).values(
                    **patch, _updated_at=datetime.now(), _version=int(existing["_version"] or 1) + 1
                )
            )
            self.db.session.add(UserDataAssetAudit(
                asset_id=asset.id, account_id=account.id, row_id=row_id, action="update",
                before_data=self._row_dict(existing), after_data=self._row_dict(updated),
            ))
        return self._row_dict(updated)

    def delete_row(self, asset_id: UUID, row_id: str, account: Account, version: int | None = None) -> None:
        asset = self.get_asset(asset_id, account)
        table = self._load_table(asset)
        existing = self.db.session.execute(select(table).where(table.c._id == row_id)).mappings().one_or_none()
        if not existing:
            raise NotFoundException("数据记录不存在")
        if version is not None and int(existing["_version"] or 1) != int(version):
            raise ValidateErrorException("数据记录已被其他操作修改，请刷新后重试")
        with self.db.auto_commit():
            self.db.session.execute(delete(table).where(table.c._id == row_id))
            self.db.session.add(UserDataAssetAudit(
                asset_id=asset.id, account_id=account.id, row_id=row_id, action="delete",
                before_data=self._row_dict(existing), after_data={},
            ))

    def add_field(self, asset_id: UUID, account: Account, field: dict[str, Any]) -> dict[str, Any]:
        asset = self.get_asset(asset_id, account)
        normalized = self._normalize_field(field)
        if any(item["name"] == normalized["name"] for item in asset.schema):
            raise ValidateErrorException("字段名称已存在")
        table = self._load_table(asset)
        with self.db.auto_commit():
            self.db.session.execute(text(
                f"ALTER TABLE {self._quote(asset.physical_table_name)} ADD COLUMN {self._quote(normalized['name'])} {self._ddl_type(normalized['type'])}"
            ))
            if normalized.get("default") is not None:
                self.db.session.execute(update(self._load_table(asset)).values(**{normalized["name"]: normalized["default"]}))
            asset.schema = [*asset.schema, normalized]
        # 新增可空字段保持现有 Workflow 契约兼容，不作废已发布版本。
        return {**normalized, "affected_workflows": []}

    def rename_field(self, asset_id: UUID, old_name: str, new_name: str, account: Account) -> dict[str, Any]:
        asset = self.get_asset(asset_id, account)
        self._validate_field_name(new_name)
        if old_name in _RESERVED_FIELDS or new_name in _RESERVED_FIELDS:
            raise ValidateErrorException("系统字段不能改名")
        if not any(item["name"] == old_name for item in asset.schema):
            raise NotFoundException("字段不存在")
        if any(item["name"] == new_name for item in asset.schema):
            raise ValidateErrorException("字段名称已存在")
        with self.db.auto_commit():
            self.db.session.execute(text(
                f"ALTER TABLE {self._quote(asset.physical_table_name)} RENAME COLUMN {self._quote(old_name)} TO {self._quote(new_name)}"
            ))
            asset.schema = [dict(item, name=new_name) if item["name"] == old_name else item for item in asset.schema]
            affected = self._invalidate_workflow_references(asset, account)
        return {"schema": asset.schema, "affected_workflows": affected}

    def delete_field(self, asset_id: UUID, field_name: str, account: Account) -> dict[str, Any]:
        asset = self.get_asset(asset_id, account)
        if field_name in _RESERVED_FIELDS:
            raise ValidateErrorException("系统字段不能删除")
        if not any(item["name"] == field_name for item in asset.schema):
            raise NotFoundException("字段不存在")
        with self.db.auto_commit():
            self.db.session.execute(text(
                f"ALTER TABLE {self._quote(asset.physical_table_name)} DROP COLUMN {self._quote(field_name)}"
            ))
            asset.schema = [item for item in asset.schema if item["name"] != field_name]
            affected = self._invalidate_workflow_references(asset, account)
        return {"schema": asset.schema, "affected_workflows": affected}

    def _invalidate_workflow_references(self, asset: UserDataAsset, account: Account) -> list[dict[str, str]]:
        """schema 变化后立即作废仍引用该表的 Workflow 发布状态。"""
        affected = []
        workflows = self.db.session.execute(select(Workflow).where(Workflow.account_id == account.id)).scalars().all()
        for workflow in workflows:
            graph_text = json.dumps({"graph": workflow.graph, "draft_graph": workflow.draft_graph}, ensure_ascii=False)
            if asset.name not in graph_text:
                continue
            workflow.status = "draft"
            workflow.is_debug_passed = False
            affected.append({"id": str(workflow.id), "name": workflow.name})
        return affected

    def _create_asset(self, account: Account, name: str, schema: list[dict[str, Any]]) -> UserDataAsset:
        asset = UserDataAsset(account_id=account.id, name=name, physical_table_name=f"user_data_{uuid7().hex}", schema=schema)
        with self.db.auto_commit():
            self.db.session.add(asset)
            self.db.session.flush()
            columns = [
                Column("_id", String(64), primary_key=True),
                Column("_source_workflow_id", String(64), nullable=True),
                Column("_source_run_id", String(64), nullable=True),
                Column("_created_at", DateTime(), nullable=False),
                Column("_updated_at", DateTime(), nullable=False),
                Column("_version", Integer(), nullable=False),
            ]
            columns.extend(Column(item["name"], _physical_type(item["type"]), nullable=True) for item in schema)
            # 使用当前 ORM 会话连接，避免 SQLite 在元数据事务内再次取连接造成锁等待。
            Table(asset.physical_table_name, MetaData(), *columns).create(
                bind=self.db.session.connection(), checkfirst=False
            )
        return asset

    def _load_table(self, asset: UserDataAsset) -> Table:
        return Table(asset.physical_table_name, MetaData(), autoload_with=self.db.session.connection())

    def _schema_from_rows(self, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        keys = list(rows[0].keys())
        return [{"name": key, "type": self._infer_type(rows[0].get(key)), "nullable": True, "default": None, "description": ""} for key in keys]

    @staticmethod
    def _infer_type(value: Any) -> str:
        if isinstance(value, bool): return "boolean"
        if isinstance(value, int): return "integer"
        if isinstance(value, float): return "float"
        if isinstance(value, (dict, list)): return "json"
        return "text"

    def _normalize_schema(self, schema: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if not isinstance(schema, list) or not schema or len(schema) > 100:
            raise ValidateErrorException("字段 schema 必须是1-100项")
        normalized = [self._normalize_field(item) for item in schema]
        if len({item["name"] for item in normalized}) != len(normalized):
            raise ValidateErrorException("字段名称不能重复")
        return normalized

    def _normalize_field(self, field: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(field, dict):
            raise ValidateErrorException("字段定义格式错误")
        name = str(field.get("name") or "").strip()
        self._validate_field_name(name)
        logical_type = str(field.get("type") or "text").lower()
        if logical_type not in LOGICAL_TYPES:
            raise ValidateErrorException(f"不支持的字段类型: {logical_type}")
        return {
            "name": name,
            "type": logical_type,
            "nullable": bool(field.get("nullable", True)),
            "default": field.get("default"),
            "description": str(field.get("description") or "")[:500],
        }

    def _validate_field_name(self, name: str) -> None:
        if not _FIELD_RE.fullmatch(name) or name in _RESERVED_FIELDS:
            raise ValidateErrorException("字段名称只支持字母、数字和下划线，且不能使用系统字段名")

    def _validate_row(self, asset: UserDataAsset, data: dict[str, Any], partial: bool = False) -> dict[str, Any]:
        if not isinstance(data, dict):
            raise ValidateErrorException("记录必须是对象")
        schema_by_name = {item["name"]: item for item in asset.schema}
        unknown = set(data) - set(schema_by_name)
        if unknown:
            raise ValidateErrorException(f"数据包含未登记字段: {', '.join(sorted(unknown))}")
        result = {}
        for name, item in schema_by_name.items():
            if name not in data:
                if partial: continue
                if item.get("default") is not None: result[name] = item["default"]
                elif not item.get("nullable", True): raise ValidateErrorException(f"字段 {name} 不能为空")
                continue
            value = data[name]
            if value is None:
                if not item.get("nullable", True): raise ValidateErrorException(f"字段 {name} 不能为空")
                result[name] = None
                continue
            result[name] = self._coerce_value(item["type"], value, name)
        return result

    @staticmethod
    def _coerce_value(logical_type: str, value: Any, name: str) -> Any:
        try:
            if logical_type == "integer": return int(value)
            if logical_type == "decimal": return Decimal(str(value))
            if logical_type == "float": return float(value)
            if logical_type == "boolean":
                if isinstance(value, bool): return value
                if str(value).lower() in {"true", "1"}: return True
                if str(value).lower() in {"false", "0"}: return False
                raise ValueError
            if logical_type == "json":
                if isinstance(value, (dict, list, int, float, bool)) or value is None: return value
                return json.loads(value)
            if logical_type == "datetime":
                return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
            return str(value)
        except (ValueError, TypeError, json.JSONDecodeError):
            raise ValidateErrorException(f"字段 {name} 的值与类型 {logical_type} 不兼容")

    def _assert_schema_compatible(self, asset: UserDataAsset, schema: list[dict[str, Any]]) -> None:
        current = {item["name"]: item for item in asset.schema}
        incoming = {item["name"]: item for item in schema}
        if set(current) != set(incoming) or any(current[name]["type"] != incoming[name]["type"] for name in current):
            raise ValidateErrorException("写入 schema 与数据表不兼容，请先在数据库管理页修改字段")

    @staticmethod
    def _quote(identifier: str) -> str:
        if not _TABLE_RE.fullmatch(identifier):
            raise ValidateErrorException("非法数据表标识")
        return '"' + identifier.replace('"', '""') + '"'

    @staticmethod
    def _ddl_type(logical_type: str) -> str:
        return {"string": "VARCHAR(255)", "text": "TEXT", "integer": "BIGINT", "decimal": "NUMERIC(18,6)", "float": "DOUBLE PRECISION", "boolean": "BOOLEAN", "date": "VARCHAR(32)", "time": "VARCHAR(32)", "datetime": "TIMESTAMP", "json": "JSON"}[logical_type]

    @staticmethod
    def _row_dict(row: Any) -> dict[str, Any]:
        return {str(key): _json_value(value) for key, value in dict(row).items()}

    @staticmethod
    def _asset_dict(asset: UserDataAsset) -> dict[str, Any]:
        return {"id": str(asset.id), "name": asset.name, "physical_table_name": asset.physical_table_name,
                "schema": asset.schema, "status": asset.status,
                "created_at": int(asset.created_at.timestamp()), "updated_at": int(asset.updated_at.timestamp())}
