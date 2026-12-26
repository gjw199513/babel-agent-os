#!/usr/bin/env python
# pyright: reportCallIssue=false, reportArgumentType=false, reportAttributeAccessIssue=false
# -*- coding: utf-8 -*-
"""Create three inspectable Code-first acceptance assets in the local account.

This is deliberately idempotent.  Each case travels through the same project
creation, fixed-HTML execution and Workflow confirmation service path used by
the UI, so the resulting assets remain available under ``/space/assets``.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any
from uuid import UUID

API_ROOT = Path(__file__).resolve().parents[1]
if str(API_ROOT) not in sys.path:
    sys.path.insert(0, str(API_ROOT))

from app.http.app import app
from app.http.module import injector
from internal.model import Account, SolutionAsset
from internal.service import CodeFirstProjectService
from pkg.sqlalchemy import SQLAlchemy


CASES: list[dict[str, Any]] = [
    {
        "name": "对话验收：平均值计算器",
        "requirement": "计算一组金额的平均值和统计结果",
        "answers": [
            "供财务同事快速核对一批订单金额。",
            "输入金额数组，以及 average、sum 或 count 这类统计操作。",
            "输出计算值、参与计算的数量和所用操作。",
            "只接受数字金额，平均值保留正常的小数精度；空数组、非数字和未知操作必须返回明确错误。",
            "用 12、18、30 计算平均值时应得到 20 和数量 3。",
        ],
        "inputs": {"numbers": [12, 18, 30], "operation": "average"},
        "expected": {"value": 20.0, "count": 3, "operation": "average"},
    },
    {
        "name": "对话验收：客户记录清洗",
        "requirement": "批量清洗 JSON 记录，检查必填字段并返回有效列表",
        "answers": [
            "供运营同事导入客户资料前筛掉不完整记录。",
            "输入 JSON 记录数组和必填字段数组，例如 name、email。",
            "输出清洗后的有效记录、有效数量和每行缺失字段。",
            "字符串字段要去掉首尾空白；必填字段为空就判为缺失；记录不是对象或输入不是数组时要返回明确错误，不自动补数据。",
            "Alice 前后空格会被清理；空 name 的记录必须出现在 missing_rows。",
        ],
        "inputs": {"records": [{"name": " Alice ", "email": "a@example.com"}, {"name": "", "email": ""}], "required_fields": ["name"]},
        "expected": {"items": [{"name": "Alice", "email": "a@example.com"}], "count": 1, "missing_rows": [{"index": 1, "missing": ["name"]}]},
    },
    {
        "name": "对话验收：文本检查器",
        "requirement": "清理用户输入文本的空白，并输出行数、字符数和预览",
        "answers": [
            "供内容运营在提交文案前快速检查文本是否干净。",
            "输入一段多行文本，可能有空行和每行两端的空白。",
            "输出清理后的文本、有效行数、字符数和完整预览。",
            "去掉每行首尾空格并丢弃空白行，但保留剩余行之间的换行；空文本要返回零行和空预览，输入不是文本时给出错误。",
            "两行带空白的输入清理后应保留两行，字符数为 7。",
        ],
        "inputs": {"text": " 第一行 \n\n 第二行 "},
        "expected": {"text": "第一行\n第二行", "line_count": 2, "character_count": 7, "preview": "第一行\n第二行"},
    },
    {
        "name": "对话示例：模糊客户表处理",
        "requirement": "我想帮运营同事把每天导出的客户表整理一下",
        "answers": [
            "运营同事要在导入 CRM 前，找出资料不完整的客户记录。",
            "输入 CSV 导出的客户记录数组，name 和 email 是必填字段。",
            "输出有效记录、有效数量，以及每条无效记录缺失的字段。",
            "去掉字符串首尾空格；必填字段为空就判无效；输入不是记录数组时返回错误。",
            "Alice 前后空格应被清理，空 name 的记录要出现在 missing_rows。",
        ],
        "inputs": {"records": [{"name": " Alice ", "email": "a@example.com"}, {"name": "", "email": ""}], "required_fields": ["name"]},
        "expected": {"items": [{"name": "Alice", "email": "a@example.com"}], "count": 1, "missing_rows": [{"index": 1, "missing": ["name"]}]},
    },
]


def _local_account_id() -> UUID:
    state_path = API_ROOT / "storage" / "local" / "local-account.json"
    account_id = json.loads(state_path.read_text(encoding="utf-8")).get("account_id")
    if not account_id:
        raise RuntimeError("本地账号状态缺少 account_id")
    return UUID(str(account_id))


def main() -> None:
    db = injector.get(SQLAlchemy)
    service = injector.get(CodeFirstProjectService)
    # Acceptance assets must have stable, inspectable expected outputs.  The
    # product path still selects a configured model when one exists; this seed
    # deliberately uses the verified baseline so a creative model rewrite
    # cannot turn a demo fixture into a misleading green result.
    service._run_coding_agent = lambda *_args, **_kwargs: {  # type: ignore[method-assign]
        "runtime": "deterministic_baseline",
        "status": "skipped",
        "reason": "acceptance_fixture",
    }
    with app.app_context():
        account = db.session.get(Account, _local_account_id())
        if account is None:
            raise RuntimeError("本地账号不存在")

        for case in CASES:
            existing = (
                db.session.query(SolutionAsset)
                .filter(SolutionAsset.account_id == account.id, SolutionAsset.name == case["name"])
                .order_by(SolutionAsset.created_at.desc())
                .first()
            )
            if existing:
                print({"name": case["name"], "status": "already_exists", "asset_url": f"/space/assets?asset_id={existing.id}"})
                continue

            project = service.create_project({"name": case["name"], "requirement": case["requirement"]}, account)
            for answer in case["answers"]:
                project = service.send_project_message(UUID(project["project_id"]), {"message": answer}, account)
            if project.get("status") != "html_ready":
                raise RuntimeError(f"{case['name']} 需求澄清后未进入 HTML 试运行：{project}")
            token = str(project["demo_url"]).split("token=", 1)[1]
            run = service.execute_demo(UUID(project["project_id"]), token, {"inputs": case["inputs"]})
            if run.get("status") != "succeeded" or run.get("output") != case["expected"]:
                raise RuntimeError(f"{case['name']} HTML 试运行失败：{run}")
            confirmed = service.confirm_project(UUID(project["project_id"]), account, {"name": case["name"]})
            print({
                "name": case["name"],
                "status": "passed",
                "project_url": f"/space/workflows/spec-to-graph?project_id={project['project_id']}",
                "asset_url": f"/space/assets?asset_id={confirmed['asset_id']}",
                "workflow_url": f"/space/workflows/{confirmed['workflow_id']}",
            })


if __name__ == "__main__":
    main()
