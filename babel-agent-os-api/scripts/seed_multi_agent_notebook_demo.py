#!/usr/bin/env python
"""创建、运行并留存 12 个模式适配的多 Agent 业务测试。

本脚本只新增对话服务、编排、版本和运行记录，绝不删除或修改已有数据。
每个新建对话服务都是可独立运行的复杂 Agent：按其职责绑定当前账号已有的
知识库、已发布工作流或无必填参数的内置工具，并使用结构化业务提示词。

执行后会在 ``storage/local/multi-agent-demo/<时间戳>/`` 留存：
* ``result.json``：完整的 API 结果和运行轨迹；
* ``report.html``：可直接在浏览器打开的测试报告与前端跳转链接。
"""

from __future__ import annotations

import argparse
import html
import json
import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.error import HTTPError
from urllib.request import Request, urlopen


FRONTEND_BASE_URL = "http://localhost:52300"

MODE_LABELS = {
    "workflow": "Workflow",
    "supervisor": "Supervisor",
    "hierarchical": "Hierarchical",
    "swarm": "Swarm",
}

# 每个案例只使用最适配的协作模式，避免把同一个业务硬套三种模式。
# Workflow 用于确定的顺序约束；Supervisor 用于中心派单和汇总；Hierarchical
# 只用于需要多层拆分、逐层回传的项目型任务。
TEST_CASES: tuple[dict[str, str], ...] = (
    {
        "id": "workflow-contract-review", "mode": "workflow",
        "name": "合同条款合规审查链路",
        "task": "按固定顺序完成合同条款抽取、政策规则校验和可签署结论；前一步输出必须成为后一步的输入。",
        "outcome": "条款事实清单、规则命中记录、例外项与可签署结论。",
        "fit_reason": "需要按不可跳过的固定顺序处理，适合确定性的 Workflow。",
    },
    {
        "id": "workflow-expense-audit", "mode": "workflow",
        "name": "差旅报销自动稽核链路",
        "task": "按单据完整性检查、费用政策校验、支付建议三个固定关卡处理一笔差旅报销申请。",
        "outcome": "缺失材料、政策校验结果、支付或退回建议。",
        "fit_reason": "每个关卡依赖上一步结论，适合固定数据流和可审计的 Workflow。",
    },
    {
        "id": "workflow-vulnerability-triage", "mode": "workflow",
        "name": "安全漏洞修复准入链路",
        "task": "按漏洞证据收集、修复门禁校验、上线窗口建议的顺序处理一个高优先级安全漏洞。",
        "outcome": "漏洞证据、修复门禁、上线或阻断建议。",
        "fit_reason": "证据、门禁、上线决策存在明确前后依赖，适合 Workflow。",
    },
    {
        "id": "supervisor-market-entry", "mode": "supervisor",
        "name": "新市场进入可行性研究",
        "task": "由一个中心协调者拆分监管、客户需求和商业可行性调研，并综合为市场进入建议。",
        "outcome": "监管风险、需求证据、商业假设与进入建议。",
        "fit_reason": "需要中心 Agent 决定派单范围并统一汇总多个独立领域结论，适合 Supervisor。",
    },
    {
        "id": "supervisor-rfp-response", "mode": "supervisor",
        "name": "企业 RFP 响应统筹",
        "task": "由中心协调者向方案与合规两个专长方向派单，汇总成可交付的 RFP 响应要点和风险清单。",
        "outcome": "需求覆盖表、合规差距、响应优先级与风险说明。",
        "fit_reason": "子任务相对独立，但最终交付必须由一个中心统一取舍和对外表达。",
    },
    {
        "id": "supervisor-renewal-risk", "mode": "supervisor",
        "name": "重点客户续约风险研判",
        "task": "由中心协调者分别收集使用信号与合同履约风险，再形成续约行动建议。",
        "outcome": "续约风险摘要、证据缺口、优先行动与客户沟通建议。",
        "fit_reason": "需要保持一个最终决策口径，同时调度多个独立分析 Agent。",
    },
    {
        "id": "hierarchical-release-program", "mode": "hierarchical",
        "name": "跨团队生产发布项目治理",
        "task": "项目总负责人向技术交付和业务验收两条管理线逐层分解任务、收集证据并逐层汇总发布决策。",
        "outcome": "分层任务回报、技术与业务门禁、发布决策与回滚条件。",
        "fit_reason": "任务天然按项目负责人、领域负责人、执行单元逐层拆分和逐层回传，适合 Hierarchical。",
    },
    {
        "id": "hierarchical-security-audit", "mode": "hierarchical",
        "name": "年度安全合规审计项目",
        "task": "审计负责人通过控制域负责人和证据执行单元，逐层组织年度安全合规审计并汇总整改建议。",
        "outcome": "控制域证据、审计发现、整改优先级与管理层摘要。",
        "fit_reason": "存在稳定的审计负责人—控制域—证据执行三级责任边界，适合 Hierarchical。",
    },
    {
        "id": "hierarchical-supply-contingency", "mode": "hierarchical",
        "name": "供应链中断应急项目",
        "task": "应急负责人通过供应保障和质量风险两条管理线，逐层核验替代方案并形成恢复计划。",
        "outcome": "替代供应证据、质量与交付风险、恢复路径和升级条件。",
        "fit_reason": "需要跨领域团队各自管理下级执行任务，再向总负责人逐层回报，适合 Hierarchical。",
    },
    {
        "id": "swarm-after-sales-routing", "mode": "swarm",
        "name": "清晰售后请求协作处理",
        "task": "处理一项已明确的售后请求；能直接答复则直接交付，只有确需跨专长处理时才移交给合适专员。",
        "outcome": "面向用户的处理结论、已完成事项与后续动作。",
        "fit_reason": "一个当前会话在平级专员间按需移交，最后由当前 Agent 直接答复，适合 Swarm。",
    },
    {
        "id": "swarm-product-question", "mode": "swarm",
        "name": "产品问题直接解答",
        "task": "回答一个描述清楚的产品使用问题；当前 Agent 无法完成时再把同一问题移交给对应专员。",
        "outcome": "直接可用的使用建议、限制说明与必要的下一步。",
        "fit_reason": "任务通常由首个 Agent 完成，少数情况才需要同级专员接力，适合 Swarm MVP。",
    },
    {
        "id": "swarm-incident-triage", "mode": "swarm",
        "name": "小型故障协作分诊",
        "task": "处理一项信息完整的小型故障；给出处理结论，必要时在业务与技术专员间移交当前处理上下文。",
        "outcome": "故障判断、已完成处置和用户可执行的后续建议。",
        "fit_reason": "保留一个当前任务和受限的同级移交，而不是建立多层任务树，适合 Swarm。",
    },
)

MODE_SCENARIOS: dict[str, tuple[dict[str, str], ...]] = {
    "workflow": (
        {"title": "Agent 1", "responsibility": "收集业务证据、识别缺口，并输出可复核的事实基线。"},
        {"title": "Agent 2", "responsibility": "基于事实基线调用工作流完成规则校验或信息聚合。"},
        {"title": "Agent 3", "responsibility": "调用工具完成实时核验，汇总为可执行的最终建议。"},
    ),
    "supervisor": (
        {"title": "主 Agent", "responsibility": "拆分任务、调用子 Agent，并基于其结果形成最终决策。"},
        {"title": "子 Agent 1", "responsibility": "独立收集证据、说明可信度和业务风险。"},
        {"title": "子 Agent 2", "responsibility": "独立调用工作流和工具，完成规则与实时信息核验。"},
    ),
    "hierarchical": (
        {"title": "Agent 1", "responsibility": "将业务目标分解为可验收的协作任务，并汇总最终结论。"},
        {"title": "Agent 2", "responsibility": "组织上游输入，形成业务事实和风险分析要求。"},
        {"title": "Agent 3", "responsibility": "组织上游输入，形成规则校验和实时核验要求。"},
        {"title": "Agent 4", "responsibility": "收集知识库证据，标记来源、可信度与证据缺口。"},
        {"title": "Agent 5", "responsibility": "调用工作流完成确定性校验，并解释返回结果。"},
        {"title": "Agent 6", "responsibility": "调用工具核验实时事实，记录工具返回或失败原因。"},
        {"title": "Agent 7", "responsibility": "综合输入，给出风险门禁、执行顺序和验收建议。"},
    ),
    "swarm": (
        {"title": "分诊 Agent", "responsibility": "直接完成清晰任务；只有确需转交时才移交当前处理上下文。"},
        {"title": "业务专员 Agent", "responsibility": "完成业务侧处理并给出可直接交付给用户的结论。"},
        {"title": "技术专员 Agent", "responsibility": "完成技术侧分析或处理并给出可直接交付给用户的结论。"},
    ),
}


class ApiClient:
    def __init__(self, base_url: str, token: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.token = token

    def request(self, method: str, path: str, payload: dict[str, Any] | None = None) -> Any:
        body = json.dumps(payload, ensure_ascii=False).encode() if payload is not None else None
        request = Request(
            f"{self.base_url}{path}",
            data=body,
            method=method,
            headers={"Authorization": f"Bearer {self.token}", "Content-Type": "application/json"},
        )
        try:
            with urlopen(request, timeout=600) as response:
                result = json.loads(response.read().decode())
        except HTTPError as exc:
            detail = exc.read().decode(errors="replace")
            raise RuntimeError(f"{method} {path} failed: HTTP {exc.code} {detail}") from exc
        if result.get("code") != "success":
            raise RuntimeError(f"{method} {path} failed: {json.dumps(result, ensure_ascii=False)}")
        return result.get("data")


@dataclass(frozen=True)
class CapabilityCatalog:
    dataset_id: str
    workflow_id: str
    tool: dict[str, Any]


def _page_items(data: Any) -> list[dict[str, Any]]:
    return list(data.get("list") or []) if isinstance(data, dict) else []


def load_capability_catalog(client: ApiClient) -> CapabilityCatalog:
    datasets = _page_items(client.request("GET", "/datasets?current_page=1&page_size=50&search_word="))
    workflows = _page_items(client.request(
        "GET", "/workflows?current_page=1&page_size=50&search_word=&status=published",
    ))
    builtin_providers = client.request("GET", "/builtin-tools")
    all_usable_tools = [
        {"type": "builtin_tool", "provider_id": str(provider["name"]), "tool_id": str(tool["name"]), "params": {}}
        for provider in builtin_providers
        for tool in provider.get("tools") or []
        if not any(item.get("required") for item in tool.get("inputs") or [])
    ]
    # 优先使用无副作用的时间工具，既能验证真实工具调用，也不要求第三方密钥。
    usable_tool = next(
        (tool for tool in all_usable_tools if tool["provider_id"] == "time" and tool["tool_id"] == "current_time"),
        all_usable_tools[0] if all_usable_tools else None,
    )
    missing = []
    if not datasets:
        missing.append("至少一个知识库")
    if not workflows:
        missing.append("至少一个已发布工作流")
    if not usable_tool:
        missing.append("至少一个无必填参数的内置工具")
    if missing:
        raise RuntimeError(f"无法生成复杂案例：当前账号缺少{'、'.join(missing)}")
    assert usable_tool is not None
    return CapabilityCatalog(str(datasets[0]["id"]), str(workflows[0]["id"]), usable_tool)


def structured_prompt(
    case: dict[str, str],
    responsibility: str,
    *,
    use_dataset: bool,
    use_workflow: bool,
    use_tool: bool,
) -> str:
    required_steps: list[str] = []
    if use_dataset:
        required_steps.append(
            "必须检索已绑定知识库；关键结论写明证据、可信度和证据缺口。不要只描述“将要检索”。"
        )
    if use_workflow:
        required_steps.append(
            "必须调用已绑定工作流完成确定性处理、校验或聚合；纳入返回结果，不能伪造。不要只描述“将要调用”。"
        )
    if use_tool:
        required_steps.append(
            "必须调用已绑定工具完成实时核验；工具失败时记录失败原因和替代方案。不要只描述“将要调用”。"
        )
    if not required_steps:
        return f"""# 业务目标
业务场景：{case['name']}
用户任务：{case['task']}
本节点职责：{responsibility}

## 执行要求
1. 只完成本节点职责，并基于用户任务和已提供的上下文直接交付结果。
2. 当前服务没有被要求调用外部工具、知识库或工作流；不要编造工具调用，也不要描述你将要做什么。
3. 信息不足时明确说明限制后，仍给出当前能够直接交付的结论、建议或内容。

## 交付标准
目标交付：{case['outcome']}
直接输出完整的 Markdown 交付物，不要输出执行计划、步骤预告或“首先我需要”。
"""
    return f"""# 业务目标
业务场景：{case['name']}
用户任务：{case['task']}
本节点职责：{responsibility}

## 强制执行步骤
{chr(10).join(f'{index}. {step}' for index, step in enumerate(required_steps, start=1))}
{len(required_steps) + 1}. 仅处理本节点职责；可使用上游结果，但要指出其中不确定性。

## 交付标准
目标交付：{case['outcome']}
按以下 Markdown 小节输出；即使没有结果也要保留小节并解释原因：
### 结论
### 证据与执行记录
### 风险与不确定性
### 交给下游 Agent 的输入
"""


def select_capability_profile(responsibility: str, catalog: CapabilityCatalog | None) -> dict[str, bool]:
    """按已定义的角色职责分配测试能力，避免每个 Agent 重复执行所有工具。"""
    if not catalog:
        return {"dataset": False, "workflow": False, "tool": False}
    normalized = responsibility.lower()
    return {
        "dataset": any(keyword in normalized for keyword in ("证据", "知识库", "检索")),
        "workflow": any(keyword in normalized for keyword in ("工作流", "规则", "校验", "聚合")),
        "tool": any(keyword in normalized for keyword in ("工具", "实时", "核验")),
    }


def create_agent_service(
    client: ApiClient,
    mode: str,
    case: dict[str, str],
    run_label: str,
    scenario: dict[str, str],
    catalog: CapabilityCatalog | None,
    runtime_config_id: str = "",
) -> dict[str, str]:
    title = scenario["title"]
    capability_profile = select_capability_profile(scenario["responsibility"], catalog)
    created = client.request("POST", "/chat-services", {
        "name": f"{MODE_LABELS[mode]}-{run_label}-{case['id']}-{title}"[:40],
        "icon": "https://cdn.imooc.com/icon.png",
        "description": f"复杂案例：{case['name']}；{scenario['responsibility']}"[:800],
    })
    service_id = str(created["id"])
    draft = client.request("GET", f"/chat-services/{service_id}/draft-chat-service-config")
    model_config = dict(draft.get("model_config") or {})
    parameters = dict(model_config.get("parameters") or {})
    parameters.update({"temperature": 0.2, "max_tokens": 1200})
    if runtime_config_id:
        model_config = {
            "runtime_config_id": runtime_config_id,
            "parameters": parameters,
        }
    else:
        model_config["parameters"] = parameters
    client.request("POST", f"/chat-services/{service_id}/draft-chat-service-config", {
        "preset_prompt": structured_prompt(
            case,
            scenario["responsibility"],
            use_dataset=capability_profile["dataset"],
            use_workflow=capability_profile["workflow"],
            use_tool=capability_profile["tool"],
        ),
        "dialog_round": 0,
        "model_config": model_config,
        # 复杂能力档按角色职责绑定一个或多个能力；直接交付档只验证服务完成自身文本职责。
        "datasets": [catalog.dataset_id] if catalog and capability_profile["dataset"] else [],
        "workflows": [catalog.workflow_id] if catalog and capability_profile["workflow"] else [],
        "tools": [catalog.tool] if catalog and capability_profile["tool"] else [],
        "retrieval_config": {"retrieval_strategy": "semantic", "k": 5, "score": 0.3},
    })
    client.request("POST", f"/chat-services/{service_id}/publish")
    return {
        "id": service_id,
        "title": title,
        "responsibility": scenario["responsibility"],
        "frontend_path": f"/space/chat-services/{service_id}",
    }


def assess_run_quality(mode: str, trace: dict[str, Any], expected_agent_count: int) -> dict[str, Any]:
    """仅核查运行拓扑、状态与能力证据；不对交付内容做自动评分。"""
    agents = list(trace.get("agents") or [])
    event_types = {
        str(event.get("event_type") or "")
        for event in trace.get("events") or []
        if isinstance(event, dict)
    }
    relation_events = [
        event for event in trace.get("events") or []
        if isinstance(event, dict) and event.get("event_type") in {"dispatch", "return"}
    ]
    expected_events = {
        "workflow": {"dispatch", "final_output", "terminated"},
        "supervisor": {"dispatch", "return", "final_output", "terminated"},
        "hierarchical": {"dispatch", "return", "final_output", "terminated"},
        "swarm": {"final_output", "terminated"},
    }[mode]
    minimum_relations = {"workflow": 2, "supervisor": 4, "hierarchical": 12, "swarm": 0}[mode]
    agent_tool_calls = [int(agent.get("tool_calls") or 0) for agent in agents]
    agent_statuses = [str(agent.get("status") or "") for agent in agents]
    topology_passed = expected_events.issubset(event_types) and len(relation_events) >= minimum_relations
    return {
        "expected_agent_count": expected_agent_count,
        "observed_agent_count": len(agents),
        "agent_count_passed": (
            1 <= len(agents) <= expected_agent_count
            if mode == "swarm" else len(agents) == expected_agent_count
        ),
        "agent_status_passed": (
            1 <= len(agents) <= expected_agent_count and all(status in {"succeeded", "skipped"} for status in agent_statuses)
            if mode == "swarm" else len(agents) == expected_agent_count and all(status == "succeeded" for status in agent_statuses)
        ),
        "topology_passed": topology_passed,
        "observed_event_types": sorted(event_types),
        "observed_relation_events": len(relation_events),
        "tool_calls_total": sum(agent_tool_calls),
        "agents_with_tool_calls": sum(1 for count in agent_tool_calls if count > 0),
        "capability_execution_observed": bool(sum(agent_tool_calls)),
        "execution_semantics_passed": (
            str(trace.get("status") or "") == "succeeded"
            and (
                1 <= len(agents) <= expected_agent_count and all(status in {"succeeded", "skipped"} for status in agent_statuses)
                if mode == "swarm" else len(agents) == expected_agent_count and all(status == "succeeded" for status in agent_statuses)
            )
            and topology_passed
        ),
    }


def seed_case_mode(
    client: ApiClient,
    mode: str,
    case: dict[str, str],
    run_label: str,
    catalog: CapabilityCatalog | None,
    runtime_config_id: str = "",
) -> dict[str, Any]:
    created = client.request(
        "POST",
        f"/agentos/multi-agent/templates/{mode}/create-orchestration",
        {"name": f"测试-{MODE_LABELS[mode]}-{case['name']}-{run_label}"[:80]},
    )
    orchestration_id = str(created["id"])
    detail = client.request("GET", f"/agentos/multi-agent/orchestrations/{orchestration_id}")
    graph = detail["draft_graph"]
    if case.get("intent_description"):
        graph["input_config"] = {
            **(graph.get("input_config") or {}),
            "intent_enabled": True,
            "intent_description": case["intent_description"],
            "intent_rejection_message": "本次任务与当前测试编排的适用范围不匹配，未启动任何 Agent。",
        }
    agent_nodes = [node for node in graph.get("nodes", []) if node.get("node_type") == "agent"]
    scenario = MODE_SCENARIOS[mode]
    if len(agent_nodes) != len(scenario):
        raise RuntimeError(f"{mode} 模板 Agent 数量变化，无法安全套用复杂案例")

    services = []
    for node, node_scenario in zip(agent_nodes, scenario, strict=True):
        node["title"] = node_scenario["title"]
        node["description"] = node_scenario["responsibility"]
        service = create_agent_service(
            client,
            mode,
            case,
            run_label,
            node_scenario,
            catalog,
            runtime_config_id=runtime_config_id,
        )
        node["chat_service_id"] = service["id"]
        node.pop("chat_service_config_id", None)
        node.pop("chat_service_config_fingerprint", None)
        services.append(service)
    saved = client.request(
        "POST",
        f"/agentos/multi-agent/orchestrations/{orchestration_id}/draft-graph",
        {"graph": graph},
    )
    trace = client.request(
        "POST",
        f"/agentos/multi-agent/orchestrations/{orchestration_id}/run",
        {"task": case["task"]},
    )
    quality = assess_run_quality(mode, trace, len(scenario))
    return {
        "business": case,
        "mode": mode,
        "mode_label": MODE_LABELS[mode],
        "orchestration_id": orchestration_id,
        "orchestration_name": detail["name"],
        "frontend_path": f"/space/agent-orchestration/{orchestration_id}",
        "graph_version_id": saved.get("graph_version_id"),
        "services": services,
        "run": {
            "workflow_result_id": trace.get("workflow_result_id"),
            "status": trace.get("status"),
            "termination_reason": trace.get("termination_reason"),
            "latency": trace.get("latency"),
            "final_result": trace.get("final_result"),
            "data_flow": trace.get("data_flow"),
            "events": trace.get("events"),
            "agents": trace.get("agents"),
            "quality": quality,
        },
    }


def _link(frontend_base_url: str, path: str, label: str) -> str:
    return f'<a href="{html.escape(frontend_base_url.rstrip("/") + path, quote=True)}">{html.escape(label)}</a>'


def render_report(result: dict[str, Any], frontend_base_url: str) -> str:
    rows = []
    for index, item in enumerate(result["cases"], start=1):
        if item.get("error"):
            rows.append(f"""
              <article class=\"case failed\"><div class=\"head\"><span class=\"index\">{index:02d}</span>
              <div><h2>{html.escape(item['business']['name'])}</h2><p>{html.escape(item['mode_label'])} 编排 · 状态：<strong>failed</strong></p></div></div>
              <p><strong>业务任务：</strong>{html.escape(item['business']['task'])}</p>
              <h3>创建或运行错误</h3><pre>{html.escape(str(item['error']))}</pre></article>""")
            continue
        run = item["run"]
        service_lines = "".join(
            f"<li><strong>{html.escape(service['title'])}</strong>：{html.escape(service['responsibility'])}"
            f"（{_link(frontend_base_url, service['frontend_path'], '查看对话服务')}）</li>"
            for service in item["services"]
        )
        final_result = html.escape(json.dumps(run["final_result"], ensure_ascii=False, indent=2))
        rows.append(f"""
          <article class=\"case {'ok' if run['status'] == 'succeeded' else 'failed'}\">
            <div class=\"head\"><span class=\"index\">{index:02d}</span><div><h2>{html.escape(item['business']['name'])}</h2>
            <p>{html.escape(item['mode_label'])} 编排 · 状态：<strong>{html.escape(str(run['status']))}</strong> · 耗时：{html.escape(str(run['latency']))} 秒</p></div></div>
            <p><strong>业务任务：</strong>{html.escape(item['business']['task'])}</p>
            <p><strong>预期交付：</strong>{html.escape(item['business']['outcome'])}</p>
            <p><strong>选择原因：</strong>{html.escape(item['business']['fit_reason'])}</p>
            <p><strong>编排：</strong>{html.escape(item['mode_label'])}，{_link(frontend_base_url, item['frontend_path'], '打开多 Agent 编排')}</p>
            <h3>Agent 分工（能力按职责绑定）</h3><ul>{service_lines}</ul>
            <h3>运行结果</h3><p>运行记录：<code>{html.escape(str(run['workflow_result_id'] or '未生成'))}</code>；结束原因：{html.escape(str(run['termination_reason']))}</p>
            <h3>运行核查（不含自动内容评分）</h3><p>编排语义：<strong>{'通过' if run['quality']['execution_semantics_passed'] else '未通过'}</strong>；
            节点：{run['quality']['observed_agent_count']}/{run['quality']['expected_agent_count']}；
            实际工具调用：{run['quality']['tool_calls_total']} 次（覆盖 {run['quality']['agents_with_tool_calls']} 个 Agent）。</p>
            <p class="{'notice-ok' if run['quality']['capability_execution_observed'] else 'notice-warn'}">
            {'已观察到实际工具/知识库/工作流调用事件；仍需按节点记录核验具体工具类型。' if run['quality']['capability_execution_observed'] else '未观察到任何实际工具调用：本次只能证明编排运行，不可宣称已完成复杂能力执行。'}</p>
            <details><summary>查看最终结果原文</summary><pre>{final_result}</pre></details>
          </article>""")
    created_at = html.escape(str(result["created_at"]))
    return f"""<!doctype html><html lang=\"zh-CN\"><head><meta charset=\"utf-8\"><title>多 Agent 模式适配测试报告</title>
    <style>body{{font-family:-apple-system,BlinkMacSystemFont,'PingFang SC',sans-serif;background:#f5f7fb;color:#172033;margin:0}}main{{max-width:1100px;margin:42px auto;padding:0 24px}}h1{{margin-bottom:6px}}.meta{{color:#667085}}.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(310px,1fr));gap:18px;margin-top:26px}}.case{{background:#fff;border:1px solid #e6eaf0;border-radius:16px;padding:22px;box-shadow:0 5px 18px #1720330b}}.case.ok{{border-top:4px solid #18a957}}.case.failed{{border-top:4px solid #e5484d}}.head{{display:flex;gap:14px;align-items:center}}.head h2{{font-size:18px;margin:0}}.head p{{margin:5px 0 0;color:#667085}}.index{{color:#fff;background:#2563eb;border-radius:9px;padding:8px;font-weight:700}}h3{{font-size:14px;margin:18px 0 8px}}p,li{{font-size:14px;line-height:1.65}}ul{{padding-left:20px}}a{{color:#155eef;text-decoration:none}}a:hover{{text-decoration:underline}}code{{word-break:break-all}}pre{{white-space:pre-wrap;background:#f7f8fa;padding:12px;border-radius:8px;font-size:12px;max-height:340px;overflow:auto}}.notice-ok{{color:#067647}}.notice-warn{{color:#b54708;font-weight:600}}</style></head>
    <body><main><h1>多 Agent 模式适配测试报告</h1><p class=\"meta\">生成时间：{created_at} · 共 {len(result['cases'])} 个独立业务案例（每种模式 3 个） · 不删除任何已有数据</p><div class=\"grid\">{''.join(rows)}</div></main></body></html>"""


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:52301")
    parser.add_argument("--frontend-base-url", default=FRONTEND_BASE_URL)
    parser.add_argument("--output-dir", default="storage/local/multi-agent-demo")
    parser.add_argument(
        "--require-capability-evidence",
        action="store_true",
        help="把未观察到实际工具调用视为失败；用于复杂 Agent 能力验收。",
    )
    parser.add_argument(
        "--direct-delivery",
        action="store_true",
        help="不绑定外部能力，只验证单 Agent 直接交付与多 Agent 编排结果交接。",
    )
    parser.add_argument(
        "--case-ids",
        default="",
        help="以逗号分隔的案例 ID；为空时运行全部案例，用于重跑受环境影响的少量案例。",
    )
    parser.add_argument(
        "--runtime-config-id",
        default="",
        help="可选：使用已登记的用户运行时聊天模型配置 ID；为空时使用默认模型配置。",
    )
    args = parser.parse_args()
    token = os.getenv("BABEL_AGENT_OS_ACCESS_TOKEN", "").strip()
    if not token:
        raise SystemExit("BABEL_AGENT_OS_ACCESS_TOKEN is required")

    run_started_at = datetime.now()
    output_dir = Path(args.output_dir) / run_started_at.strftime("%Y%m%d-%H%M%S")
    output_dir.mkdir(parents=True, exist_ok=False)
    client = ApiClient(args.base_url, token)
    catalog = None if args.direct_delivery else load_capability_catalog(client)
    cases: list[dict[str, Any]] = []

    def persist() -> tuple[Path, Path]:
        failed = [
            item for item in cases
            if item.get("error")
            or not item["run"]["quality"]["execution_semantics_passed"]
            or (args.require_capability_evidence and not item["run"]["quality"]["capability_execution_observed"])
        ]
        result = {
            "created_at": run_started_at.isoformat(timespec="seconds"),
            "base_url": args.base_url,
            "frontend_base_url": args.frontend_base_url,
            "capabilities": (
                {"dataset_id": catalog.dataset_id, "workflow_id": catalog.workflow_id, "tool": catalog.tool}
                if catalog else {"profile": "direct_delivery"}
            ),
            "summary": {
                "total": len(cases),
                "passed": len(cases) - len(failed),
                "failed": len(failed),
                "require_capability_evidence": args.require_capability_evidence,
                "runtime_config_id": args.runtime_config_id or None,
            },
            "cases": cases,
        }
        json_path = output_dir / "result.json"
        html_path = output_dir / "report.html"
        json_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        html_path.write_text(render_report(result, args.frontend_base_url), encoding="utf-8")
        return json_path, html_path

    selected_case_ids = {
        item.strip()
        for item in args.case_ids.split(",")
        if item.strip()
    }
    selected_cases = tuple(
        case for case in TEST_CASES
        if not selected_case_ids or case["id"] in selected_case_ids
    )
    unknown_case_ids = selected_case_ids - {case["id"] for case in TEST_CASES}
    if unknown_case_ids:
        raise SystemExit(f"unknown case ids: {', '.join(sorted(unknown_case_ids))}")

    for business in selected_cases:
        mode = business["mode"]
        try:
            cases.append(seed_case_mode(
                client,
                mode,
                business,
                run_started_at.strftime("%m%d-%H%M"),
                catalog,
                runtime_config_id=args.runtime_config_id,
            ))
        except Exception as exc:
            cases.append({"business": business, "mode": mode, "mode_label": MODE_LABELS[mode], "error": str(exc)})
        persist()

    json_path, html_path = persist()
    print(json_path)
    print(html_path)
    failed = [
        item for item in cases
        if item.get("error")
        or not item["run"]["quality"]["execution_semantics_passed"]
        or (args.require_capability_evidence and not item["run"]["quality"]["capability_execution_observed"])
    ]
    if failed:
        raise SystemExit(f"{len(failed)} / {len(cases)} cases failed; artifacts have been retained at {output_dir}")


if __name__ == "__main__":
    main()
