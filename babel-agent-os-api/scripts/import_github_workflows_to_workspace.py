#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Import all GitHub builtin workflow templates into the local workspace.

The importer is intentionally idempotent: an existing workflow is identified
by the current account and its stable ``tool_call_name`` and is left intact.
"""

from __future__ import annotations

import json
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, cast

import yaml


API_ROOT = Path(__file__).resolve().parents[1]
if str(API_ROOT) not in sys.path:
    sys.path.insert(0, str(API_ROOT))

from app.http.app import app  # noqa: E402
from internal.core.builtin_workflows.builtin_workflow_manager import BuiltinWorkflowManager  # noqa: E402
from internal.extension.database_extension import db  # noqa: E402
from internal.model import Account  # noqa: E402
from internal.model.workflow import Workflow  # noqa: E402


LOCAL_ACCOUNT_FILE = API_ROOT / "storage" / "local" / "local-account.json"
LOCAL_DATABASE = API_ROOT / "storage" / "local" / "sqlite" / "babel-agent-os.db"


def _account_id() -> str:
    configured = os.getenv("BABEL_AGENT_OS_LOCAL_ACCOUNT_ID", "").strip()
    if configured:
        return configured
    data = json.loads(LOCAL_ACCOUNT_FILE.read_text(encoding="utf-8"))
    account_id = str(data.get("account_id", "")).strip()
    if not account_id:
        raise RuntimeError(f"本地账号文件缺少 account_id: {LOCAL_ACCOUNT_FILE}")
    return account_id


def _draft_graph(workflow_data: dict[str, Any]) -> dict[str, Any]:
    if isinstance(workflow_data.get("graph"), dict):
        return workflow_data["graph"]
    if isinstance(workflow_data.get("nodes"), list) and isinstance(workflow_data.get("edges"), list):
        return {"nodes": workflow_data["nodes"], "edges": workflow_data["edges"]}
    return {"nodes": [], "edges": []}


def _backup_database() -> Path:
    backup_path = LOCAL_DATABASE.with_suffix(
        f".{datetime.now().strftime('%Y%m%d-%H%M%S')}.before-github-workflow-import.bak"
    )
    shutil.copy2(LOCAL_DATABASE, backup_path)
    return backup_path


def import_workflows() -> dict[str, Any]:
    account_id = _account_id()
    backup_path = _backup_database()

    with app.app_context():
        account = db.session.get(Account, account_id)
        if account is None:
            raise RuntimeError(f"当前本地账号不存在于数据库: {account_id}")

        manager = BuiltinWorkflowManager()
        templates = [item for item in manager.get_builtin_workflows() if item.source_kind == "github"]
        existing: dict[str, Any] = {
            str(workflow.tool_call_name): workflow.id
            for workflow in db.session.query(Workflow).filter(Workflow.account_id == account.id).all()
        }
        imported: list[dict[str, str]] = []
        skipped: list[dict[str, str]] = []

        try:
            for template in templates:
                workflow_data = yaml.safe_load(template.yaml_content) or {}
                tool_call_name = str(
                    workflow_data.get("tool_call_name")
                    or template.name.lower().replace(" ", "_")
                )
                if tool_call_name in existing:
                    skipped.append({"name": template.name, "tool_call_name": tool_call_name})
                    continue

                workflow = cast(Any, Workflow)(
                    account_id=account.id,
                    name=template.name,
                    tool_call_name=tool_call_name,
                    icon=template.icon,
                    description=template.description,
                    draft_graph=_draft_graph(workflow_data),
                    graph={},
                    is_debug_passed=False,
                    status="draft",
                    created_at=datetime.now(),
                    updated_at=datetime.now(),
                )
                db.session.add(workflow)
                db.session.flush()
                existing[tool_call_name] = workflow.id
                imported.append({"id": str(workflow.id), "name": template.name, "tool_call_name": tool_call_name})
            db.session.commit()
        except Exception:
            db.session.rollback()
            raise

    return {
        "account_id": account_id,
        "template_count": len(templates),
        "imported_count": len(imported),
        "skipped_count": len(skipped),
        "imported": imported,
        "skipped": skipped,
        "backup": str(backup_path),
    }


if __name__ == "__main__":
    print(json.dumps(import_workflows(), ensure_ascii=False, indent=2))
