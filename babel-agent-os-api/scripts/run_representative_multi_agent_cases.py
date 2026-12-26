#!/usr/bin/env python
"""以真实对话服务和网页搜索，验证四种多 Agent 编排模式的代表性案例。

这个脚本只新增测试用对话服务、编排、版本和运行记录，不修改既有服务。
每个需要外部事实的角色只绑定一个 Tavily 搜索工具；编排层不接管或
覆盖服务自身的模型、Prompt 或工具配置。测试结果会保留在 ``/tmp``，同时
运行记录可直接从多 Agent 页面查看。
"""

from __future__ import annotations

import argparse
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any

try:
    from scripts import seed_multi_agent_notebook_demo as demo
except ModuleNotFoundError:  # 兼容 `python scripts/<file>.py` 的直接执行方式。
    import seed_multi_agent_notebook_demo as demo


REPRESENTATIVE_CASES: tuple[dict[str, str], ...] = (
    {
        "id": "workflow-eu-ai-act-brief",
        "mode": "workflow",
        "name": "AI 产品进入欧盟的合规简报",
        "task": (
            "为一家向欧盟销售招聘辅助 AI 的 SaaS 团队制作一页上线前简报。"
            "先核实 EU AI Act 对高风险系统、透明度和人类监督的公开要求，"
            "再将要求映射成上线门禁，最后给出按优先级排序的 30 天行动清单。"
        ),
        "outcome": "带来源的合规事实、上线门禁表和可执行的 30 天行动清单。",
        "fit_reason": "法规事实、控制映射和行动方案存在严格先后依赖，适合固定数据流。",
        "intent_description": "仅处理企业 AI 产品进入欧盟前的合规研究、控制映射与行动简报任务。",
    },
    {
        "id": "supervisor-b2b-ai-launch",
        "mode": "supervisor",
        "name": "B2B AI 助手上市可行性决策",
        "task": (
            "为面向中型制造企业的 AI 维修助手制作上市建议。主管需要汇总两个独立结论："
            "客户价值与竞品信号，以及数据安全与采购风险；最后交付是否进入试点、试点范围、"
            "成功指标和不能承诺的事项。所有外部事实必须来自本次真实搜索结果。"
        ),
        "outcome": "统一的试点决策、两类证据、风险边界、成功指标和对外承诺清单。",
        "fit_reason": "两个领域可独立调研，但决策口径和最终交付必须由中心角色统一。",
        "intent_description": "仅处理需要多领域调研后由主管统一形成 B2B AI 产品上市、试点或投资决策的任务。",
    },
    {
        "id": "hierarchical-ai-incident-readiness",
        "mode": "hierarchical",
        "name": "企业 AI 事件响应演练准入",
        "task": (
            "为计划上线内部代码助手的企业制定一次事件响应演练的准入结论。"
            "请从安全响应、隐私与日志留存、业务连续性三个证据域分别检索公开最佳实践，"
            "由领域负责人整合后交由项目负责人形成演练范围、阻断条件、升级路径和管理层摘要。"
        ),
        "outcome": "分层证据包、领域结论、演练准入决定、阻断条件和升级路线。",
        "fit_reason": "执行证据由叶子角色产出，领域负责人再汇总，最终由项目负责人统一验收。",
        "intent_description": "仅处理企业 AI 系统安全、隐私、连续性相关的事件响应演练准入、分层证据与管理决策任务。",
    },
    {
        "id": "swarm-api-incident-response",
        "mode": "swarm",
        "name": "开发者 API 故障协作处置",
        "task": (
            "处理一条已描述清楚的开发者支持请求：客户反馈 API 在发布后间歇返回 429，"
            "并且不知道应查看哪些指标。先检索 HTTP 429 和限流重试的可靠公开资料，"
            "给出客户可立即执行的排查、重试和升级步骤。若当前角色无法负责某部分，"
            "只在交付了自己的完整证据或诊断结果后，移交给允许的同级专员。"
        ),
        "outcome": "可直接发给客户的排障步骤、证据来源、升级条件和明确的最终责任人。",
        "fit_reason": "同一清晰事件由当前专员优先闭环，只有确实需要跨专长时才受限移交。",
        "intent_description": "仅处理已描述清楚的开发者 API 故障、限流、重试、排障和客户支持协作任务。",
    },
)


REPRESENTATIVE_SCENARIOS: dict[str, tuple[dict[str, str], ...]] = {
    "workflow": (
        {"title": "法规研究 Agent", "responsibility": "网页搜索官方或权威来源，交付 EU AI Act 适用性与义务事实包。"},
        {"title": "控制映射 Agent", "responsibility": "网页搜索可靠实施资料，结合上游法规事实交付上线控制和阻断门禁。"},
        {"title": "交付编辑 Agent", "responsibility": "基于已完成的事实包和门禁表，交付面向管理层的一页行动简报。"},
    ),
    "supervisor": (
        {"title": "上市主管 Agent", "responsibility": "综合已完成的市场与风险交付，形成唯一的试点决策与对外口径。"},
        {"title": "客户价值研究 Agent", "responsibility": "网页搜索制造业 AI 维修助手的客户价值与竞品信号，交付证据化市场结论。"},
        {"title": "安全采购研究 Agent", "responsibility": "网页搜索企业 AI 采购的数据安全与治理风险，交付可直接用于决策的风险结论。"},
    ),
    "hierarchical": (
        {"title": "项目负责人 Agent", "responsibility": "基于下级完整交付，形成 AI 事件响应演练的最终准入决定和管理层摘要。"},
        {"title": "安全响应负责人 Agent", "responsibility": "汇总下级安全响应证据，交付本领域演练范围和阻断条件。"},
        {"title": "治理连续性负责人 Agent", "responsibility": "汇总下级隐私、日志和业务连续性证据，交付本领域演练范围和阻断条件。"},
        {"title": "安全证据 Agent", "responsibility": "网页搜索权威安全事件响应最佳实践，交付可核查的演练证据包。"},
        {"title": "攻击面证据 Agent", "responsibility": "网页搜索代码助手或生成式 AI 的安全风险资料，交付可核查的演练证据包。"},
        {"title": "隐私日志证据 Agent", "responsibility": "网页搜索隐私、审计日志和保留期限的公开最佳实践，交付可核查的证据包。"},
        {"title": "连续性证据 Agent", "responsibility": "网页搜索业务连续性与故障升级最佳实践，交付可核查的演练证据包。"},
    ),
    "swarm": (
        {"title": "分诊与证据 Agent", "responsibility": "网页搜索 HTTP 429、限流与重试的可靠资料，优先直接交付完整的初步处置结论。"},
        {"title": "客户沟通 Agent", "responsibility": "网页搜索开发者支持沟通与升级信息，交付可直接发给客户的排障与升级说明。"},
        {"title": "技术处置 Agent", "responsibility": "网页搜索 API 限流、退避和可观测性资料，交付可直接执行的技术诊断结论。"},
    ),
}


def load_search_catalog(client: demo.ApiClient) -> demo.CapabilityCatalog:
    """只选择由服务端环境变量托管凭据的单一 Tavily 搜索工具。"""
    providers = client.request("GET", "/builtin-tools")
    for provider in providers:
        if provider.get("name") != "tavily":
            continue
        for tool in provider.get("tools") or []:
            if tool.get("name") == "tavily_search":
                return demo.CapabilityCatalog(
                    dataset_id="",
                    workflow_id="",
                    tool={
                        "type": "builtin_tool",
                        "provider_id": "tavily",
                        "tool_id": "tavily_search",
                        "params": {
                            "search_depth": "basic",
                            "topic": "general",
                            "max_results": 5,
                            "include_answer": False,
                        },
                    },
                )
    raise RuntimeError("未找到 Tavily 搜索工具")


def resolve_runtime_config(client: demo.ApiClient, requested_id: str) -> str:
    if requested_id:
        return requested_id
    configs = client.request("GET", "/runtime/configs?config_type=chat_model")
    for config in configs:
        if str(config.get("model_name") or "").strip() == "gemma4:31b":
            return str(config["id"])
    raise RuntimeError("未找到 gemma4:31b 运行时配置；请用 --runtime-config-id 指定可用模型")


def configure_representative_scenarios(force_swarm_handoff: bool = False) -> None:
    scenarios = dict(REPRESENTATIVE_SCENARIOS)
    if force_swarm_handoff:
        scenarios["swarm"] = (
            {
                "title": "分诊与证据 Agent",
                "responsibility": (
                    "网页搜索 HTTP 429、限流与重试的可靠资料，完成诊断证据包后，"
                    "必须在第一行使用 HANDOFF: 技术处置 Agent，将同一任务交给技术专员完成最终客户答复。"
                ),
            },
            *REPRESENTATIVE_SCENARIOS["swarm"][1:],
        )
    demo.MODE_SCENARIOS.update(scenarios)
    demo.select_capability_profile = lambda responsibility, catalog: {
        "dataset": False,
        "workflow": False,
        "tool": bool(catalog and "网页搜索" in responsibility),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:52301")
    parser.add_argument("--frontend-base-url", default=demo.FRONTEND_BASE_URL)
    parser.add_argument("--runtime-config-id", default="")
    parser.add_argument("--output-dir", default="/tmp/babel-agent-os-multi-agent-representative")
    parser.add_argument("--case-ids", default="", help="逗号分隔的案例 ID；为空时运行四种模式。")
    parser.add_argument("--force-swarm-handoff", action="store_true", help="仅用于验证 Swarm 的受限移交路径。")
    args = parser.parse_args()
    token = os.getenv("BABEL_AGENT_OS_ACCESS_TOKEN", "").strip()
    if not token:
        raise SystemExit("BABEL_AGENT_OS_ACCESS_TOKEN is required")

    configure_representative_scenarios(args.force_swarm_handoff)
    started_at = datetime.now()
    output_dir = Path(args.output_dir) / started_at.strftime("%Y%m%d-%H%M%S")
    output_dir.mkdir(parents=True, exist_ok=False)
    client = demo.ApiClient(args.base_url, token)
    catalog = load_search_catalog(client)
    runtime_config_id = resolve_runtime_config(client, args.runtime_config_id)
    cases: list[dict[str, Any]] = []
    result_path = output_dir / "result.json"
    selected_ids = {item.strip() for item in args.case_ids.split(",") if item.strip()}
    unknown_ids = selected_ids - {case["id"] for case in REPRESENTATIVE_CASES}
    if unknown_ids:
        raise SystemExit(f"unknown case ids: {', '.join(sorted(unknown_ids))}")
    selected_cases = [
        case for case in REPRESENTATIVE_CASES
        if not selected_ids or case["id"] in selected_ids
    ]
    if args.force_swarm_handoff and any(case["mode"] != "swarm" for case in selected_cases):
        raise SystemExit("--force-swarm-handoff 只能与 Swarm 案例一起运行")

    def persist() -> None:
        result_path.write_text(json.dumps({
            "created_at": started_at.isoformat(timespec="seconds"),
            "runtime_config_id": runtime_config_id,
            "search_tool": catalog.tool,
            "cases": cases,
        }, ensure_ascii=False, indent=2), encoding="utf-8")

    persist()
    for case in selected_cases:
        print(f"RUNNING {case['mode']}: {case['name']}", flush=True)
        try:
            cases.append(demo.seed_case_mode(
                client,
                case["mode"],
                case,
                started_at.strftime("%m%d-%H%M"),
                catalog,
                runtime_config_id=runtime_config_id,
            ))
        except Exception as exc:
            cases.append({
                "business": case,
                "mode": case["mode"],
                "mode_label": demo.MODE_LABELS[case["mode"]],
                "error": str(exc),
            })
        persist()
        print(f"FINISHED {case['mode']}", flush=True)

    persist()
    report_path = output_dir / "report.html"
    report_path.write_text(demo.render_report({"created_at": started_at.isoformat(timespec="seconds"), "cases": cases}, args.frontend_base_url), encoding="utf-8")
    failures = [
        item for item in cases
        if item.get("error")
        or not item["run"]["quality"]["execution_semantics_passed"]
        or not item["run"]["quality"]["capability_execution_observed"]
    ]
    print(result_path)
    print(report_path)
    if failures:
        raise SystemExit(f"{len(failures)} / {len(cases)} representative cases failed")


if __name__ == "__main__":
    main()
