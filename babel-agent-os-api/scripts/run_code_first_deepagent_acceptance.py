#!/usr/bin/env python
# pyright: reportCallIssue=false, reportArgumentType=false, reportAttributeAccessIssue=false
# -*- coding: utf-8 -*-
"""Run three durable Code-first acceptance projects through real DeepAgents.

Unlike the historical fixture seeder, this script never replaces either the
InterviewSubAgent or CodeImplementationSubAgent.  A run fails immediately if
the selected account model cannot produce a real InterviewSubAgent trace.
Every completed case is intentionally kept as a navigable local asset.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any
from uuid import UUID

API_ROOT = Path(__file__).resolve().parents[1]
if str(API_ROOT) not in sys.path:
    sys.path.insert(0, str(API_ROOT))

from app.http.app import app
from app.http.module import injector
from internal.model import Account
from internal.service import CodeFirstProjectService
from pkg.sqlalchemy import SQLAlchemy


CASES: list[dict[str, Any]] = [
    {
        "name": "平均值计算器",
        "requirement": "我想做个小工具，帮财务看看一批订单金额到底有没有问题。",
        "answers": {
            "goal": "供财务同事快速核对一批订单金额的统计结果，先用于内部日常检查。",
            "input_source": "用户在页面输入金额数组，并选择 average、sum 或 count 的统计方式，例如 [12, 18, 30]。",
            "expected_output": "页面显示计算结果、参与计算的数量和使用的操作。",
            "key_steps": "校验输入是否为数字数组，按操作计算并返回结构化结果。",
            "rules_and_boundaries": "空数组、非数字和未知操作都要返回明确错误；平均值保留正常小数精度。",
            "acceptance": "输入 [12,18,30] 和 average 时，结果 value 为 20、count 为 3。",
        },
        "fallback_answer": "重点是输入校验清楚、页面直接展示结构化结果，并为常见错误给出可读提示。",
        "inputs": {"numbers": [12, 18, 30], "operation": "average"},
    },
    {
        "name": "客户记录清洗",
        "requirement": "运营每天导出的客户表很乱，我想先整理后再导入 CRM。",
        "answers": {
            "goal": "供运营同事在导入 CRM 前找出资料不完整的客户记录。",
            "input_source": "输入 JSON 客户记录数组和必填字段数组，例如 name、email。",
            "expected_output": "返回清洗后的有效记录、有效数量和每条无效记录缺失的字段。",
            "key_steps": "逐条清洗字符串字段，检查必填字段，分别汇总有效记录和缺失字段。",
            "rules_and_boundaries": "字符串去首尾空白；必填字段为空即无效；输入不是记录数组时明确报错，不自动补数据。",
            "acceptance": "Alice 前后空格要被清理；空 name 的记录必须出现在 missing_rows。",
        },
        "fallback_answer": "这是运营内部表格导入前的检查，输入输出要能让人快速核对每一条无效数据。",
        "inputs": {"records": [{"name": " Alice ", "email": "a@example.com"}, {"name": "", "email": ""}], "required_fields": ["name"]},
    },
    {
        "name": "文本检查器",
        "requirement": "我需要在提交文案之前简单看看文本是不是干净的。",
        "answers": {
            "goal": "供内容运营在提交文案前快速检查并整理多行文本。",
            "input_source": "输入一段多行文本，可能有空行和每行两端的空白。",
            "expected_output": "输出清理后的文本、有效行数、字符数和完整预览。",
            "key_steps": "按行去首尾空格、丢弃空白行、保留有效行之间换行，并统计行数和字符数。",
            "rules_and_boundaries": "空文本返回零行和空预览；输入不是文本时返回明确错误。",
            "acceptance": "两行带空白的输入清理后保留两行，字符数正确。",
        },
        "fallback_answer": "页面只需输入文本并立即展示清理后的内容、行数、字符数与预览，异常也要清楚。",
        "inputs": {"text": " 第一行 \n\n 第二行 "},
    },
]


def _local_account_id() -> UUID:
    payload = json.loads((API_ROOT / "storage" / "local" / "local-account.json").read_text(encoding="utf-8"))
    return UUID(str(payload["account_id"]))


def _reply_for(project: dict[str, Any], case: dict[str, Any]) -> str:
    question = project["conversation"][-1]
    field = str(question.get("data", {}).get("field") or "")
    return str(case["answers"].get(field) or case["fallback_answer"])


def _require_real_interview(project: dict[str, Any]) -> None:
    clarification = project.get("clarification") or {}
    runtime = clarification.get("runtime") or {}
    if clarification.get("mode") != "deepagent" or runtime.get("runtime") != "deepagents.create_deep_agent":
        raise RuntimeError(f"InterviewSubAgent 未实际运行：{json.dumps(runtime, ensure_ascii=False)}")


def main() -> None:
    run_label = datetime.now().strftime("%Y%m%d-%H%M%S")
    db = injector.get(SQLAlchemy)
    service = injector.get(CodeFirstProjectService)
    with app.app_context():
        account = db.session.get(Account, _local_account_id())
        if account is None:
            raise RuntimeError("本地账号不存在")
        for case in CASES:
            project = service.create_project(
                {"name": f"DeepAgent 验收 {run_label}：{case['name']}", "requirement": case["requirement"]},
                account,
            )
            _require_real_interview(project)
            turns: list[dict[str, Any]] = []
            while project["status"] == "clarifying":
                if len(turns) >= 5:
                    raise RuntimeError(f"{case['name']} 超过五轮仍未完成：{project['clarification']}")
                answer = _reply_for(project, case)
                question = project["conversation"][-1]
                turns.append({"field": question.get("data", {}).get("field"), "question": question.get("content"), "answer": answer})
                project = service.send_project_message(UUID(project["project_id"]), {"message": answer}, account)
                if project["status"] == "clarifying":
                    _require_real_interview(project)
            if project["status"] != "html_ready":
                raise RuntimeError(f"{case['name']} 未进入 HTML 试运行：{project['status']}")
            token = str(project["demo_url"]).split("token=", 1)[1]
            run = service.execute_demo(UUID(project["project_id"]), token, {"inputs": case["inputs"]})
            if run.get("status") != "succeeded" or not isinstance(run.get("output"), dict):
                raise RuntimeError(f"{case['name']} HTML 试运行失败：{run}")
            confirmed = service.confirm_project(UUID(project["project_id"]), account, {"name": project["contract"]["name"]})
            print(json.dumps({
                "name": project["contract"]["name"],
                "status": "passed",
                "interview_runtime": project["clarification"]["runtime"],
                "turns": turns,
                "html_output": run["output"],
                "project_url": f"/space/workflows/spec-to-graph?project_id={project['project_id']}",
                "asset_url": f"/space/assets?asset_id={confirmed['asset_id']}",
                "workflow_url": f"/space/workflows/{confirmed['workflow_id']}",
            }, ensure_ascii=False))


if __name__ == "__main__":
    main()
