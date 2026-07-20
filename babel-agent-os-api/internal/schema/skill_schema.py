#!/usr/bin/env python
# -*- coding: utf-8 -*-
from marshmallow import Schema, fields, pre_dump

from internal.lib.helper import datetime_to_timestamp
from internal.model import Skill, SkillVersion
from pkg.paginator import PaginatorReq
from wtforms import StringField
from wtforms.validators import Optional


class GetSkillsWithPageReq(PaginatorReq):
    search_word = StringField("search_word", default="", validators=[Optional()])
    status = StringField("status", default="", validators=[Optional()])


class SkillResp(Schema):
    id = fields.UUID(dump_default="")
    display_name = fields.String(dump_default="")
    original_name = fields.String(dump_default="")
    description = fields.String(dump_default="")
    draft_files = fields.List(fields.Dict(), dump_default=[])
    draft_manifest = fields.List(fields.Dict(), dump_default=[])
    storage_prefix = fields.String(dump_default="")
    workspace_path = fields.String(dump_default="")
    working_tree_status = fields.String(dump_default="synced")
    working_tree_skill_md_hash = fields.String(dump_default="")
    working_tree_package_hash = fields.String(dump_default="")
    default_version_id = fields.UUID(dump_default=None)
    status = fields.String(dump_default="draft")
    skill_md_hash = fields.String(dump_default="")
    package_hash = fields.String(dump_default="")
    static_scan_status = fields.String(dump_default="pending")
    static_scan_report = fields.Dict(dump_default={})
    llm_scan_status = fields.String(dump_default="not_run")
    llm_scan_report = fields.Dict(dump_default={})
    llm_report_language = fields.String(allow_none=True)
    version_count = fields.Integer(dump_default=0)
    duplicate_candidates = fields.List(fields.String(), dump_default=[])
    references = fields.List(fields.Dict(), dump_default=[])
    updated_at = fields.Integer(dump_default=0)
    created_at = fields.Integer(dump_default=0)

    @pre_dump
    def process_data(self, data: Skill, **kwargs):
        return {
            "id": data.id,
            "display_name": data.display_name,
            "original_name": data.original_name,
            "description": data.description,
            "draft_files": getattr(data, "current_files", None) or data.draft_files or [],
            "draft_manifest": data.draft_manifest or [],
            "storage_prefix": data.storage_prefix or "",
            "workspace_path": getattr(data, "current_workspace_path", ""),
            "working_tree_status": data.working_tree_status or "synced",
            "working_tree_skill_md_hash": data.working_tree_skill_md_hash or "",
            "working_tree_package_hash": data.working_tree_package_hash or "",
            "default_version_id": data.default_version_id,
            "status": data.status,
            "skill_md_hash": data.skill_md_hash,
            "package_hash": data.package_hash,
            "static_scan_status": data.static_scan_status,
            "static_scan_report": data.static_scan_report or {},
            "llm_scan_status": data.llm_scan_status,
            "llm_scan_report": data.llm_scan_report or {},
            "llm_report_language": data.llm_report_language,
            "version_count": getattr(data, "version_count", 0),
            "duplicate_candidates": getattr(data, "duplicate_candidates", []),
            "references": getattr(data, "references", []),
            "updated_at": datetime_to_timestamp(data.updated_at),
            "created_at": datetime_to_timestamp(data.created_at),
        }


class SkillListResp(Schema):
    id = fields.UUID(dump_default="")
    display_name = fields.String(dump_default="")
    original_name = fields.String(dump_default="")
    description = fields.String(dump_default="")
    default_version_id = fields.UUID(dump_default=None)
    status = fields.String(dump_default="draft")
    static_scan_status = fields.String(dump_default="pending")
    static_risk_level = fields.String(dump_default="none")
    llm_scan_status = fields.String(dump_default="not_run")
    version_count = fields.Integer(dump_default=0)
    references = fields.List(fields.Dict(), dump_default=[])
    updated_at = fields.Integer(dump_default=0)
    created_at = fields.Integer(dump_default=0)

    @pre_dump
    def process_data(self, data: Skill, **kwargs):
        report = data.static_scan_report or {}
        return {
            "id": data.id,
            "display_name": data.display_name,
            "original_name": data.original_name,
            "description": data.description,
            "default_version_id": data.default_version_id,
            "status": data.status,
            "static_scan_status": data.static_scan_status,
            "static_risk_level": report.get("risk_level", "none"),
            "llm_scan_status": data.llm_scan_status,
            "version_count": getattr(data, "version_count", 0),
            "references": getattr(data, "references", []),
            "updated_at": datetime_to_timestamp(data.updated_at),
            "created_at": datetime_to_timestamp(data.created_at),
        }


class SkillVersionResp(Schema):
    id = fields.UUID(dump_default="")
    skill_id = fields.UUID(dump_default="")
    version_number = fields.Integer(dump_default=0)
    parent_version_id = fields.UUID(allow_none=True)
    manifest = fields.List(fields.Dict(), dump_default=[])
    skill_md_hash = fields.String(dump_default="")
    package_hash = fields.String(dump_default="")
    commit_message = fields.String(dump_default="")
    static_scan_report = fields.Dict(dump_default={})
    llm_scan_report = fields.Dict(dump_default={})
    llm_report_language = fields.String(allow_none=True)
    is_default = fields.Boolean(dump_default=False)
    changed_file_count = fields.Integer(dump_default=0)
    changed_file_paths = fields.List(fields.String(), dump_default=[])
    deleted_file_paths = fields.List(fields.String(), dump_default=[])
    created_at = fields.Integer(dump_default=0)

    @pre_dump
    def process_data(self, data: SkillVersion, **kwargs):
        return {
            "id": data.id,
            "skill_id": data.skill_id,
            "version_number": data.version_number,
            "parent_version_id": data.parent_version_id,
            "manifest": data.manifest or [],
            "skill_md_hash": data.skill_md_hash,
            "package_hash": data.package_hash,
            "commit_message": data.commit_message,
            "static_scan_report": data.static_scan_report or {},
            "llm_scan_report": data.llm_scan_report or {},
            "llm_report_language": data.llm_report_language,
            "is_default": getattr(data, "default_version_id", None) == data.id,
            "changed_file_count": len(
                [item for item in (data.files or []) if item.get("path")]
            ),
            "changed_file_paths": [
                item["path"]
                for item in (data.files or [])
                if item.get("path") and not item.get("deleted")
            ],
            "deleted_file_paths": [
                item["path"]
                for item in (data.files or [])
                if item.get("path") and item.get("deleted")
            ],
            "created_at": datetime_to_timestamp(data.created_at),
        }
