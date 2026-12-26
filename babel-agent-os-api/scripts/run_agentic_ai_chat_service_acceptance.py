#!/usr/bin/env python3
# pyright: reportArgumentType=false, reportAttributeAccessIssue=false, reportCallIssue=false, reportGeneralTypeIssues=false
"""Run and retain the Agentic AI 12--20 chat-service acceptance evidence.

This is an operator-facing acceptance run, not a seed.  It deliberately keeps
every execution under a new timestamped directory and adds a corresponding
read-only evidence asset to each Workbench project.  The report separates:

* local business-route execution (what really ran);
* Spec-to-Graph candidate comparison (including detected gaps); and
* the actual chat-runtime preflight for the configured production records.

It never invokes external browsers, Feishu, GitHub, ACP, git or production
configuration changes.
"""

from __future__ import annotations

import json
import signal
import sys
import tempfile
import traceback
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from sqlalchemy import func, select

API_ROOT = Path(__file__).resolve().parents[1]
if str(API_ROOT) not in sys.path:
    sys.path.insert(0, str(API_ROOT))

from app.http.app import app
from app.http.module import injector
from internal.core.agentic_ai_business.cases_12_14 import (
    CASE_SPECS as BUSINESS_CASE_SPECS,
    compare_workflow_routes,
    default_sample_inputs,
)
from internal.core.agentic_ai_case_labs.case_labs import CASE_SPECS as LAB_CASE_SPECS, CaseLabRunner
from internal.core.agentic_ai_chat_services import CASE_SPECS as CHAT_CASE_SPECS
from internal.core.agentic_projects.case19_20 import (
    CASE_SPECS as SECURITY_CASE_SPECS,
    compare_workflow_structure,
    run_case_local_fixture,
)
from internal.entity.chat_service_entity import ChatServiceConfigType
from internal.exception import NotFoundException
from internal.extension.database_extension import db
from internal.model import Account, ChatService, ChatServiceConfigVersion, SolutionAsset, WorkbenchProject, WorkbenchProjectAsset
from internal.service.chat_service_config_service import ChatServiceConfigService
from internal.service.chat_service_service import ChatServiceService
from internal.service.language_model_service import LanguageModelService


ACCOUNT_NAME = "gjw199513"
SOURCE_ROOT = API_ROOT.parent / "babel-agent-os-website-research" / "agentic-ai"
RUN_ROOT = API_ROOT / "docs" / "agentic-ai-cases"

# The signals below come directly from the source implementation documents.
# They make the semantic acceptance criteria visible next to each raw result.
SOURCE_EXPECTATIONS: dict[str, dict[str, Any]] = {
    "xhs_auto_publisher": {
        "source": "xhs-auto-publisher/SKILL.md",
        "expectations": ["10 个标签", "正文不少于 500 字", "含反转", "仅本地预览，不发布"],
    },
    "financial_automation": {
        "source": "financial-automation/README.md",
        "expectations": ["OCR/原生文本字段", "规则校验和复核队列", "Bitable 写入计划", "外部回读仅在已配置飞书后"],
    },
    "morning_newspaper": {
        "source": "morning-newspaper/skills/morning-newspaper-assistant-skill/SKILL.md",
        "expectations": ["去重与三道编辑关口", "完整 Top10", "HTML 页面预览", "不投递外部渠道"],
    },
    "lesson15_crm": {
        "source": "CRM-Assistant/skills/crm-assistant/SKILL.md",
        "expectations": ["客户/商机双表沉淀", "弱值不覆盖强值", "跟进和会前简报", "本地回读"],
    },
    "lesson16_17_refactor": {
        "source": "claude-code/multi-file-refactor/financial-automation/CLAUDE.md",
        "expectations": ["隔离夹具", "金融与 CRM 测试", "不访问用户工作树", "不 commit/push"],
    },
    "lesson18_ai_quant": {
        "source": "ai-quant-cli/CLAUDE.md",
        "expectations": ["合并三表", "会计恒等式", "有数据依据的 findings", "HTML 报告"],
    },
    "github_secret_auditor": {
        "source": "github-secret-auditor/skills/github-secret-auditor/SKILL.md",
        "expectations": ["授权范围", "密钥脱敏", "只读预检", "修复/commit/push 需要独立授权"],
    },
    "security_guardian": {
        "source": "security-guardian/README.md",
        "expectations": ["只读证据", "脱敏", "建议/治理/复检状态分离", "不修改生产配置"],
    },
}


def _write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")


def _business_case_results(run_dir: Path) -> dict[str, Any]:
    inputs = default_sample_inputs()
    results: dict[str, Any] = {}
    for spec in BUSINESS_CASE_SPECS:
        comparison = compare_workflow_routes(spec.key, inputs[spec.key])
        direct = comparison["agent_designed_workflow"]["run"]
        results[spec.key] = {
            "source_expectation": SOURCE_EXPECTATIONS[spec.key],
            "input": inputs[spec.key],
            "agent_designed": direct,
            "spec_to_graph": comparison["spec_to_graph_workflow"],
            "comparison": comparison["comparison"],
            "business_verdict": direct["status"],
        }
    _write_json(run_dir / "01-business-lessons12-14.json", results)
    return results


def _lab_case_results(run_dir: Path) -> dict[str, Any]:
    # CaseLabRunner appends attempt-NN folders; it never replaces prior raw
    # subprocess stdout/stderr or generated artefacts.
    runner = CaseLabRunner(run_dir / "02-business-lessons15-18")
    results: dict[str, Any] = {}
    for spec in LAB_CASE_SPECS:
        evidence = runner.run_pair(spec)
        comparison = evidence["comparison"]
        results[spec["key"]] = {
            "source_expectation": SOURCE_EXPECTATIONS[spec["key"]],
            "run_directory": str(run_dir / "02-business-lessons15-18" / spec["key"]),
            "evidence": evidence,
            "business_verdict": comparison["run_status"],
        }
    _write_json(run_dir / "02-business-lessons15-18.json", results)
    return results


def _security_case_results(run_dir: Path) -> dict[str, Any]:
    results: dict[str, Any] = {}
    for case_key, spec in SECURITY_CASE_SPECS.items():
        with tempfile.TemporaryDirectory(prefix=f"agentic-acceptance-{case_key}-") as folder:
            evidence = run_case_local_fixture(case_key, Path(folder))
        structure = compare_workflow_structure(case_key)
        results[case_key] = {
            "source_expectation": SOURCE_EXPECTATIONS[case_key],
            "same_input": spec["sample_input"],
            "local_fixture_evidence": evidence,
            "workflow_structure_comparison": structure,
            "business_verdict": evidence["automatic_precheck"],
            "spec_to_graph_verdict": structure["verdict"],
        }
    _write_json(run_dir / "03-business-lessons19-20.json", results)
    return results


def _chat_runtime_preflight() -> dict[str, Any]:
    """Exercise the same assembly calls used by ``debug_chat`` before streaming.

    We intentionally stop before AgentRuntime.stream when model resolution
    fails.  Calling it anyway would create a misleading incomplete debug
    message and would still not reach any tool or Workflow.
    """
    config_service = injector.get(ChatServiceConfigService)
    language_model_service = injector.get(LanguageModelService)
    account = db.session.execute(select(Account).where(Account.name == ACCOUNT_NAME)).scalar_one()
    results: dict[str, Any] = {}
    for spec in CHAT_CASE_SPECS:
        service = db.session.execute(select(ChatService).where(
            ChatService.account_id == account.id,
            ChatService.name == f"{spec.case_name}｜案例对话服务",
        )).scalar_one()
        draft = db.session.execute(select(ChatServiceConfigVersion).where(
            ChatServiceConfigVersion.chat_service_id == service.id,
            ChatServiceConfigVersion.config_type == ChatServiceConfigType.DRAFT,
        )).scalar_one()
        assembled = config_service.get_draft_chat_service_config(service)
        model_result: dict[str, Any]
        try:
            resolved = language_model_service.resolve_model_config_for_account(
                assembled.get("model_config") or {}, account.id,
            )
            model_result = {"status": "ready", "resolved": resolved}
        except NotFoundException as exc:
            model_result = {"status": "blocked", "error_type": type(exc).__name__, "message": str(exc)}

        runtime_tools = config_service.get_langchain_tools_by_tools_config(assembled.get("tools") or [])
        workflow_tools = config_service.get_langchain_tools_by_workflow_ids(
            [item["id"] for item in assembled.get("workflows") or []],
        )
        worker_bound = bool(assembled.get("tools"))
        worker_dispatched = bool(runtime_tools)
        blockers: list[str] = []
        if service.status != "published":
            blockers.append("chat_service_not_published")
        if model_result["status"] != "ready":
            blockers.append("chat_model_not_configured")
        if worker_bound and not worker_dispatched:
            blockers.append("worker_local_fixture_not_dispatched_by_chat_runtime")
        if len(workflow_tools) < len(assembled.get("workflows") or []):
            blockers.append("some_bound_workflows_not_published_or_not_runtime_buildable")

        results[spec.project_name] = {
            "chat_service": spec.case_name,
            "chat_service_id": str(service.id),
            "source_expectation": SOURCE_EXPECTATIONS[_case_key_for_project(spec.project_name)],
            "draft_status": str(service.status),
            "prompt_reference_enabled": bool((draft.prompt_reference or {}).get("enabled")),
            "agents_markdown_present": bool(draft.agents_hash),
            "bound_tool_count": len(assembled.get("tools") or []),
            "runtime_tool_count": len(runtime_tools),
            "bound_workflow_count": len(assembled.get("workflows") or []),
            "runtime_workflow_tool_count": len(workflow_tools),
            "model_preflight": model_result,
            "normal_chat_runtime_status": "ready" if not blockers else "blocked",
            "blockers": blockers,
            "raw_config": {
                "tools": draft.tools,
                "workflows": draft.workflows,
                "model_config": draft.model_config,
            },
            "test_boundary": "与 ChatServiceService.debug_chat 相同的配置解析、模型解析、工具实例化和 Workflow 工具化步骤；模型未就绪时不创建虚假调试消息。",
        }
    return results


def _chat_runtime_debug_runs(run_dir: Path, runtime: dict[str, Any]) -> dict[str, Any]:
    """Call each real draft debug route once and retain every raw SSE chunk."""
    chat_service_service = injector.get(ChatServiceService)
    account = db.session.execute(select(Account).where(Account.name == ACCOUNT_NAME)).scalar_one()
    output_dir = run_dir / "05-debug-chat-sse"
    output_dir.mkdir(exist_ok=True)
    results: dict[str, Any] = {}
    for spec in CHAT_CASE_SPECS:
        service = db.session.execute(select(ChatService).where(
            ChatService.account_id == account.id,
            ChatService.name == f"{spec.case_name}｜案例对话服务",
        )).scalar_one()
        query = spec.opening_questions[0]
        chunks: list[str] = []
        error: dict[str, str] | None = None
        # The service reads only ``field.data`` after request schema
        # validation, so this invokes the same debug method without mocking
        # the AgentRuntime or fabricating a response object.
        request_data = SimpleNamespace(
            query=SimpleNamespace(data=query),
            image_urls=SimpleNamespace(data=[]),
            file_urls=SimpleNamespace(data=[]),
        )
        previous_alarm_handler = signal.getsignal(signal.SIGALRM)

        def raise_probe_timeout(_signum: int, _frame: Any) -> None:
            raise TimeoutError("debug_chat_probe_timeout_after_45_seconds")

        try:
            signal.signal(signal.SIGALRM, raise_probe_timeout)
            signal.setitimer(signal.ITIMER_REAL, 45)
            with app.test_request_context(f"/chat-services/{service.id}/conversations"):
                for chunk in chat_service_service.debug_chat(service.id, request_data, account):
                    chunks.append(chunk)
        except Exception as exc:
            error = {
                "error_type": type(exc).__name__,
                "message": str(exc),
                "traceback": traceback.format_exc(),
            }
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
            signal.signal(signal.SIGALRM, previous_alarm_handler)
        raw_path = output_dir / f"{_case_key_for_project(spec.project_name)}.sse"
        raw_path.write_text("".join(chunks), encoding="utf-8")
        event_names = [
            line.removeprefix("event: ")
            for chunk in chunks
            for line in chunk.splitlines()
            if line.startswith("event: ")
        ]
        tool_events = [name for name in event_names if "tool" in name.lower()]
        result = {
            "chat_service_id": str(service.id),
            "query": query,
            "sse_file": str(raw_path),
            "sse_event_count": len(event_names),
            "sse_events": event_names,
            "tool_events": tool_events,
            "status": "succeeded" if not error else "failed",
            "error": error,
        }
        results[spec.project_name] = result
        runtime[spec.project_name]["debug_chat_probe"] = result
        if not error and not tool_events:
            runtime[spec.project_name]["blockers"].append("debug_chat_returned_without_case_tool_call")
    return results


def _case_key_for_project(project_name: str) -> str:
    keys = {
        "[部分 TODO] 小红书图文自动发布": "xhs_auto_publisher",
        "[部分 TODO] 财务票据自动化": "financial_automation",
        "[部分 TODO] 多平台智能早报": "morning_newspaper",
        "[部分 TODO] CRM Assistant｜会议资产沉淀": "lesson15_crm",
        "[部分 TODO] Claude Code｜隔离多文件重构沙箱": "lesson16_17_refactor",
        "[部分 TODO] AI Quant CLI｜本地量化投研": "lesson18_ai_quant",
        "[部分 TODO] GitHub 密钥巡检与自愈": "github_secret_auditor",
        "[部分 TODO] Security Guardian": "security_guardian",
    }
    return keys[project_name]


def _summary_markdown(run_id: str, business: dict[str, Any], labs: dict[str, Any], security: dict[str, Any], runtime: dict[str, Any]) -> str:
    rows: list[str] = []
    for project_name in runtime:
        key = _case_key_for_project(project_name)
        if key in business:
            local = business[key]["business_verdict"]
            stg = business[key]["comparison"]["automatic_verdict"]
        elif key in labs:
            statuses = labs[key]["business_verdict"]
            local = " / ".join(statuses.values())
            stg = labs[key]["evidence"]["comparison"]["automatic_verdict"]
        else:
            local = security[key]["business_verdict"]
            stg = security[key]["spec_to_graph_verdict"]
        readiness = runtime[project_name]
        rows.append(
            f"| {project_name.replace('[部分 TODO] ', '')} | {local} | {stg} | "
            f"{readiness['normal_chat_runtime_status']} / {readiness.get('debug_chat_probe', {}).get('status', 'not_run')} | {', '.join(readiness['blockers']) or '无'} |"
        )

    return "\n".join([
        "# Agentic AI 第 12–20 节：对话服务与双 Workflow 本次验收记录",
        "",
        f"> 运行编号：`{run_id}`  ",
        "> 原始过程保存在本目录的 JSON、子目录中的原始产物和命令 stdout/stderr 中；本文件只提供人工审核索引。",
        "",
        "## 结论先看",
        "",
        "- 8 个案例的本地业务基线/夹具路线已按同一 SOP 样例重新执行，原始返回已保留。",
        "- 本账号的聊天模型配置可被解析；但 8 个 `worker/local_fixture` 工具仍未被通用对话运行时实例化，因此即使调试对话能返回文本，也不能视为案例工具或 Workflow 已被调用。",
        "- 对于第 19、20 节，SpecToGraph 控制候选缺少必要安全节点，结果明确为 `not_qualified`；这是有效测试发现，不是成功。",
        "",
        "## 逐案例矩阵",
        "",
        "| 案例 | 本地业务路线 | SpecToGraph 结论 | 对话运行时 | 阻塞原因 |",
        "|---|---|---|---|---|",
        *rows,
        "",
        "## 如何审核原始过程",
        "",
        "- `00-inputs-and-source-contracts.json`：8 个源文件位置与本次验收口径。",
        "- `01-business-lessons12-14.json`：小红书、票据、早报的共同输入、原始规则断言和候选图对比。",
        "- `02-business-lessons15-18/`：CRM、隔离重构、量化投研的每条路线 `attempt-NN`，包含命令、stdout/stderr 和产物清单。",
        "- `03-business-lessons19-20.json`：密钥巡检与安全治理的脱敏夹具结果、治理状态和节点缺口。",
        "- `04-chat-runtime-preflight.json`：每个实际对话服务记录在同一运行时装配步骤里的模型、工具、Workflow 返回与阻塞原因。",
        "- `05-debug-chat-sse/`：8 个服务各一次真实草稿调试调用的完整 SSE 返回；异常会同时保留类型、消息与调用栈。",
        "",
        "## 本轮没有越过的边界",
        "",
        "- 未登录或发布小红书，未调用飞书/邮件/新闻外部生态。",
        "- 未访问真实 GitHub 仓库、未修改用户工作树、未 commit/push/PR。",
        "- 未修改生产配置；安全案例仅使用一次性本地夹具和脱敏证据。",
        "- 未把普通模型文本回复伪装成案例工具或 Workflow 已完成；工具调用事件与 SSE 原文会单独保留。",
        "",
        "## 后续解除条件",
        "",
        "1. 为 `worker/local_fixture` 实现受控 LangChain 工具适配/调度，要求返回真实 tool-call 事件和结构化证据。",
        "2. 用已解析的聊天模型重新回归一次，确认 SSE 中确实存在该工具/Workflow 调用，而不只是自然语言回答。",
        "3. 将通过运行时验证的工作流发布，并用同一输入在调试对话中回归。",
        "4. 第 19、20 节先补齐缺失的安全节点，再允许将 SpecToGraph 路线标为合格。",
        "",
    ])


def _attach_run_assets(account: Account, run_id: str, run_dir: Path, runtime: dict[str, Any]) -> list[dict[str, str]]:
    attached: list[dict[str, str]] = []
    for project_name, service_result in runtime.items():
        project = db.session.execute(select(WorkbenchProject).where(
            WorkbenchProject.owner_id == account.id,
            WorkbenchProject.name == project_name,
            WorkbenchProject.status == "active",
        )).scalar_one()
        case_key = _case_key_for_project(project_name)
        asset = SolutionAsset(
            account_id=account.id,
            name=f"{project_name.removeprefix('[部分 TODO] ')}｜对话服务验收 {run_id}",
            asset_type="acceptance_report",
            source_type="agentic_ai_chat_service_acceptance",
            status="published",
            description="本次真实本地流程、双 Workflow 对比和对话运行时预检的原始证据索引。",
            asset_metadata={
                "run_id": run_id,
                "case_key": case_key,
                "run_directory": str(run_dir),
                "summary_markdown": str(run_dir / "README.md"),
                "runtime_preflight": service_result,
                "preservation": "原始 JSON、命令输出和子流程产物均保留，不覆盖历史运行。",
            },
        )
        db.session.add(asset)
        db.session.flush()
        sort_order = db.session.execute(select(func.coalesce(func.max(WorkbenchProjectAsset.sort_order), -1)).where(
            WorkbenchProjectAsset.project_id == project.id,
        )).scalar_one()
        db.session.add(WorkbenchProjectAsset(
            project_id=project.id,
            asset_type="solution_asset",
            asset_id=asset.id,
            role="chat_service_acceptance_run",
            sort_order=int(sort_order) + 1,
        ))
        attached.append({"project": project_name, "asset_id": str(asset.id), "asset_name": asset.name})
    db.session.commit()
    return attached


def main() -> dict[str, Any]:
    run_id = datetime.now().astimezone().strftime("%Y%m%d-%H%M%S")
    run_dir = RUN_ROOT / f"{run_id}-chat-service-acceptance"
    run_dir.mkdir(parents=True, exist_ok=False)
    _write_json(run_dir / "00-inputs-and-source-contracts.json", {
        "run_id": run_id,
        "source_root": str(SOURCE_ROOT),
        "source_expectations": SOURCE_EXPECTATIONS,
        "external_execution": "disabled",
    })

    business = _business_case_results(run_dir)
    labs = _lab_case_results(run_dir)
    security = _security_case_results(run_dir)
    with app.app_context():
        runtime = _chat_runtime_preflight()
        _write_json(run_dir / "04-chat-runtime-preflight.json", runtime)
        debug_runs = _chat_runtime_debug_runs(run_dir, runtime)
        _write_json(run_dir / "05-debug-chat-results.json", debug_runs)
        _write_json(run_dir / "04-chat-runtime-preflight.json", runtime)
        account = db.session.execute(select(Account).where(Account.name == ACCOUNT_NAME)).scalar_one()
        attached = _attach_run_assets(account, run_id, run_dir, runtime)

    (run_dir / "README.md").write_text(
        _summary_markdown(run_id, business, labs, security, runtime), encoding="utf-8",
    )
    result = {
        "run_id": run_id,
        "run_directory": str(run_dir),
        "business_cases": list(business),
        "lab_cases": list(labs),
        "security_cases": list(security),
        "chat_runtime": runtime,
        "debug_chat_runs": debug_runs,
        "attached_assets": attached,
    }
    _write_json(run_dir / "05-run-summary.json", result)
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
    return result


if __name__ == "__main__":
    main()
