#!/usr/bin/env python3
# pyright: reportArgumentType=false, reportAttributeAccessIssue=false, reportCallIssue=false, reportGeneralTypeIssues=false
"""Run only the real debug-chat probes for the 12--20 case services.

The full local-business acceptance run is intentionally expensive because it
executes CRM, isolated refactor and quantitative-research fixtures.  This
command reuses that retained evidence and probes the actual conversation entry
points separately, so a slow model response cannot force those business tests
to be repeated.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from sqlalchemy import select

API_ROOT = Path(__file__).resolve().parents[1]
if str(API_ROOT) not in sys.path:
    sys.path.insert(0, str(API_ROOT))

from app.http.app import app
from app.http.module import injector
from internal.extension.database_extension import db
from internal.model import Account
from scripts.run_agentic_ai_chat_service_acceptance import (
    ACCOUNT_NAME,
    RUN_ROOT,
    _attach_run_assets,
    _chat_runtime_debug_runs,
    _chat_runtime_preflight,
)


def _write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")


def _latest_completed_business_run() -> Path:
    completed = [
        path for path in RUN_ROOT.glob("*-chat-service-acceptance")
        if (path / "05-run-summary.json").is_file() and (path / "README.md").is_file()
    ]
    if not completed:
        raise RuntimeError("未找到已完成的本地业务验收记录，先运行 run_agentic_ai_chat_service_acceptance.py")
    return max(completed, key=lambda path: path.name)


def _readme(run_id: str, business_run: Path, runtime: dict[str, Any]) -> str:
    rows = []
    for project, result in runtime.items():
        debug = result["debug_chat_probe"]
        error = (debug["error"] or {}).get("error_type", "")
        stored_workflow_count = len((result.get("raw_config") or {}).get("workflows") or [])
        rows.append(
            f"| {project.removeprefix('[部分 TODO] ')} | {debug['status']} | {debug['sse_event_count']} | "
            f"{stored_workflow_count} | {result['bound_workflow_count']} | "
            f"{result['runtime_workflow_tool_count']} | {', '.join(debug['tool_events']) or '无'} | {error or '无'} |"
        )
    return "\n".join([
        "# Agentic AI 对话服务：真实调试调用记录",
        "",
        f"> 运行编号：`{run_id}`  ",
        f"> 已关联的完整本地业务验收：[README.md]({business_run / 'README.md'})。本次只测真实对话入口，避免重复执行已保留的 CRM/重构/量化业务链路。",
        "",
        "## 真实调用结果",
        "",
        "| 对话服务 | 调用状态 | SSE 事件数 | 配置 Workflow | 已发布 Workflow | 可运行 Workflow 工具 | 案例工具事件 | 异常 |",
        "|---|---|---:|---:|---:|---:|---|---|",
        *rows,
        "",
        "每个 `.sse` 文件都保留了完整返回；若发生超时或运行时异常，`05-debug-chat-results.json` 保存异常类型、消息和调用栈。",
        "",
        "## 配置保持与运行时可用性",
        "",
        "- `配置 Workflow` 是对话服务草稿配置中实际保存的两条候选路线；此数字用于发现配置读取时被意外删写的问题。",
        "- `已发布 Workflow` 是通用运行时允许进入执行阶段的路线数。草稿 Workflow 会保留在资产配置中，但不会直接执行。",
        "- `可运行 Workflow 工具` 还要求 Workflow 图可构建；它为 0 时，SSE 只能证明模型可响应，不能证明流程被调用。",
        "",
        "## 判定规则",
        "",
        "- 有 SSE 文本不等于案例可用；必须同时看到案例工具或 Workflow 的调用事件，才能宣称对话服务驱动了案例流程。",
        "- 当前 `worker/local_fixture` 未被通用运行时实例化时，正常预期是没有案例工具事件；这必须保留为平台 TODO。",
        "- 单个调用上限为 45 秒，超时会作为真实失败证据保存，其他案例继续运行。",
        "",
        "## 运行时观察（不阻断主 SSE）",
        "",
        "首轮探针（`20260718-163404`）中，Security Guardian 调用结束后，后台对话标题生成器期望模型返回 JSON，但模型返回了普通文本，产生 `OutputParserException`。主 SSE 已完整返回，因此这不是调用成功依据或失败掩盖；影响是会话标题可能没有更新。后续应为标题生成增加纯文本降级逻辑，并把该异常纳入运行时回归。",
        "",
    ])


def main() -> dict[str, Any]:
    run_id = datetime.now().astimezone().strftime("%Y%m%d-%H%M%S")
    run_dir = RUN_ROOT / f"{run_id}-chat-runtime-debug-probe"
    run_dir.mkdir(parents=True, exist_ok=False)
    business_run = _latest_completed_business_run()
    with app.app_context():
        runtime = _chat_runtime_preflight()
        _write_json(run_dir / "04-chat-runtime-preflight.json", runtime)
        debug_runs = _chat_runtime_debug_runs(run_dir, runtime)
        _write_json(run_dir / "05-debug-chat-results.json", debug_runs)
        _write_json(run_dir / "04-chat-runtime-preflight.json", runtime)
        account = db.session.execute(select(Account).where(Account.name == ACCOUNT_NAME)).scalar_one()
        attached = _attach_run_assets(account, run_id, run_dir, runtime)
    (run_dir / "README.md").write_text(_readme(run_id, business_run, runtime), encoding="utf-8")
    result = {
        "run_id": run_id,
        "run_directory": str(run_dir),
        "business_run": str(business_run),
        "runtime": runtime,
        "debug_runs": debug_runs,
        "attached_assets": attached,
    }
    _write_json(run_dir / "06-debug-probe-summary.json", result)
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
    return result


if __name__ == "__main__":
    main()
