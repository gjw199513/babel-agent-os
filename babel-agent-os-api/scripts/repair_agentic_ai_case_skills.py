#!/usr/bin/env python3
"""Materialize and verify the three Section 12--14 Skill workspaces.

Older case registration created Skill metadata records without a physical
``SKILL.md`` package.  This command is intentionally idempotent: it restores
the package through ``SkillService``, commits a first version if one is absent,
and writes a human-readable verification record without deleting prior test
evidence.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, cast
from uuid import UUID

from sqlalchemy import select

API_ROOT = Path(__file__).resolve().parents[1]
if str(API_ROOT) not in sys.path:
    sys.path.insert(0, str(API_ROOT))

from app.http.app import app
from internal.core.agentic_ai_business.cases_12_14 import (
    CASE_SPECS,
    default_sample_inputs,
    register_cases_12_14,
)
from internal.extension.database_extension import db
from internal.model import Account, Skill, SkillVersion
from internal.service.skill_service import SkillService


ACCOUNT_NAME = "gjw199513"
RUN_ROOT = API_ROOT / "docs/agentic-ai-cases"


def _write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _readme(run_id: str, checks: list[dict[str, Any]]) -> str:
    rows = [
        f"| {item['case_name']} | {item['working_tree_status']} | {item['file_count']} | "
        f"{item['version_count']} | {'通过' if item['passed'] else '失败'} |"
        for item in checks
    ]
    return "\n".join([
        "# Agentic AI 第 12–14 节 Skill 工作区修复与验证",
        "",
        f"> 运行编号：`{run_id}`",
        "",
        "## 原因",
        "",
        "此前案例注册仅创建了 Skill 元数据和占位清单，没有实际 `SKILL.md` 工作区，也没有版本记录；因此 UI 会显示 `skillManager.workspaceUnavailable`。这与中文名称无关。",
        "",
        "## 修复后检查",
        "",
        "| Skill | 工作区状态 | 文件数 | 版本数 | 结果 |",
        "|---|---|---:|---:|---|",
        *rows,
        "",
        "每个 Skill 现在都包含真实 `SKILL.md`、可打开的本地工作区和至少一个不可变版本。内容保留本地 SOP、硬规则、受控 Worker 交接及不执行外部写操作的边界。",
        "",
        "## 保留的限制",
        "",
        "Skill 资产现在可以打开、阅读、版本化和被引用；但其外部浏览器、飞书、实时采集等执行能力仍是明确 TODO，不能据此误判为外部生态已接通。",
        "",
    ])


def main() -> dict[str, Any]:
    run_id = datetime.now().astimezone().strftime("%Y%m%d-%H%M%S")
    run_dir = RUN_ROOT / f"{run_id}-skill-workspace-repair"
    run_dir.mkdir(parents=True, exist_ok=False)

    with app.app_context():
        account = db.session.execute(select(Account).where(Account.name == ACCOUNT_NAME)).scalar_one()
        register_cases_12_14(account, default_sample_inputs())
        service = SkillService(db)
        checks = []
        for case in CASE_SPECS:
            original_name = f"[部分 TODO] {case.case_name} 外部生态 Skill"
            skill = db.session.execute(
                select(Skill).where(Skill.account_id == account.id, Skill.original_name == original_name)
            ).scalar_one()
            detail = cast(Any, service.get_detail(cast(UUID, skill.id), account))
            version_count = db.session.query(SkillVersion).filter(SkillVersion.skill_id == skill.id).count()
            paths = [item["path"] for item in detail.current_files]
            passed = (
                detail.working_tree_status == "synced"
                and paths == ["SKILL.md"]
                and version_count >= 1
                and Path(detail.current_workspace_path).is_dir()
            )
            checks.append({
                "case_name": case.case_name,
                "skill_id": str(skill.id),
                "workspace_path": detail.current_workspace_path,
                "working_tree_status": detail.working_tree_status,
                "file_paths": paths,
                "file_count": len(paths),
                "version_count": version_count,
                "passed": passed,
            })

    result = {
        "run_id": run_id,
        "reason": "Skill metadata existed without a physical SKILL.md workspace or version.",
        "checks": checks,
        "all_passed": all(item["passed"] for item in checks),
    }
    _write_json(run_dir / "01-skill-workspace-verification.json", result)
    (run_dir / "README.md").write_text(_readme(run_id, checks), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return result


if __name__ == "__main__":
    main()
