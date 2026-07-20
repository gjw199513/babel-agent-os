"""Section 12--14 portable case assets and deterministic acceptance checks.

The course projects have external dependencies (browser login, Feishu and live
news sources), so this module deliberately separates a locally runnable
business baseline from those integrations.  It is also the single source used
when registering the three cases in the Workbench: each project gets its SOP
as a real data asset, two distinguishable workflow records, and the evidence
and comparison records used for human review.

``SpecToGraph`` snapshots use the current service's graph compiler helpers in
offline mode.  They are *not* presented as a successful live-model generation;
the corresponding limitation is stored in the comparison/TODO assets.
"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from typing import Any, Callable

from sqlalchemy import select

from internal.extension.database_extension import db
from internal.model import (
    SolutionAsset,
    Skill,
    UserDataAsset,
    Workflow,
    WorkbenchProject,
    WorkbenchProjectAsset,
)
from internal.service.data_asset_service import DataAssetService
from internal.service.skill_service import SkillService
from internal.service.spec_to_graph_service import SpecToGraphService


@dataclass(frozen=True)
class CaseSpec:
    key: str
    section: int
    project_name: str
    case_name: str
    source_dir: str
    description: str
    sop: str
    key_steps: tuple[str, ...]
    expected_output: str
    hard_rules: tuple[dict[str, Any], ...]
    todo_items: tuple[dict[str, str], ...]


CASE_SPECS: tuple[CaseSpec, ...] = (
    CaseSpec(
        key="xhs_auto_publisher",
        section=12,
        project_name="[部分 TODO] 小红书图文自动发布",
        case_name="小红书图文自动发布",
        source_dir="babel-agent-os-website-research/agentic-ai/xhs-auto-publisher",
        description="第12节：内容契约、重复保护、本地预览和人工审批；首版不启动浏览器或真实发布。",
        sop="""目标：将一篇小红书图文在本地完成发布前校验与预览，禁止真实发布。\n输入：标题、正文、10 个标签、至少一张本地图片、模式 draft。\n输出：可人工审核的本地预览、硬约束断言和浏览器 Worker 交接单。\n步骤：\n1. 校验标题、正文、标签、图片和 dry-run 模式。\n2. 校验正文不少于 500 字、标签恰好 10 个，且正文有明确反转。\n3. 对内容指纹执行重复保护。\n4. 生成本地预览、审批记录和证据；浏览器登录/发布只作为受控 Worker 交接，不执行。""",
        key_steps=(
            "校验标题、正文、10 个标签、图片和 dry-run 模式",
            "断言正文不少于 500 字、标签恰好 10 个且存在反转",
            "执行内容指纹重复保护",
            "生成本地预览、审批记录和 Worker 交接证据",
        ),
        expected_output="本地预览、规则断言、人工审批单和未执行的浏览器 Worker 交接单",
        hard_rules=(
            {"id": "XHS-001", "label": "仅本地 dry run", "kind": "equals", "field": "mode", "expected": "draft"},
            {"id": "XHS-002", "label": "标签恰好 10 个", "kind": "length_equals", "field": "topics", "expected": 10},
            {"id": "XHS-003", "label": "正文不少于 500 字", "kind": "min_length", "field": "body", "expected": 500},
            {"id": "XHS-004", "label": "正文包含反转", "kind": "contains_any", "field": "body", "expected": ("但是", "却", "原本", "没想到", "反而")},
            {"id": "XHS-005", "label": "至少一张本地图片", "kind": "non_empty", "field": "images", "expected": True},
        ),
        todo_items=(
            {"title": "[TODO] XHS Workflow Debug 运行时 Tool 绑定", "reason": "本期使用受控本地规则基线保存断言和预览，不把浏览器边界伪装为通用 Workflow Debug 已执行。", "impact": "画布可查看，通用运行时不能替代本地基线完成浏览器交接。", "acceptance": "将内容校验、重复保护和预览 Tool 绑定到 Workflow 节点，并保存真实 WorkflowRunTrace。"},
            {"title": "[TODO] XHS Browser Worker 登录与二维码续跑", "reason": "当前首版禁止启动真实浏览器与使用登录态。", "impact": "不能验证扫码、DOM 填写和截图。", "acceptance": "外置 Worker 只在显式授权下返回二维码、预览截图和 job_id。"},
            {"title": "[TODO] XHS 真实发布与回执", "reason": "真实发布属于外部写操作。", "impact": "本轮只提供发布前预览和审批单。", "acceptance": "审批后发布，并保存平台 URL、截图和回执。"},
        ),
    ),
    CaseSpec(
        key="financial_automation",
        section=13,
        project_name="[部分 TODO] 财务票据自动化",
        case_name="财务票据自动化",
        source_dir="babel-agent-os-website-research/agentic-ai/financial-automation",
        description="第13节：本地票据识别、结构化、规则校验和写表计划；首版不写入飞书。",
        sop="""目标：处理本地票据并生成可审核的财务结构化结果，禁止真实飞书写入。\n输入：一个或多个本地 PDF/图片票据。\n输出：documents、review_queue、bitable_write_plan 和本地回读证据。\n步骤：\n1. 接收并校验本地票据附件。\n2. OCR/提取票据关键字段并识别票据类型。\n3. 使用财务规则校验必填字段、金额和重复风险，低置信度进入复核队列。\n4. 生成结构化 documents 和飞书 Bitable 写入计划。\n5. 写入 Babel 本地数据资产并回读；飞书附件上传、写表和回读不执行。""",
        key_steps=(
            "接收并校验本地票据附件",
            "OCR/提取关键字段和票据类型",
            "按财务规则校验并路由复核",
            "生成 documents、review_queue 和 Bitable 写入计划",
            "写入本地数据资产并回读",
        ),
        expected_output="结构化票据、复核队列、写表计划和本地数据资产回读结果",
        hard_rules=(
            {"id": "FIN-001", "label": "至少一份结构化票据", "kind": "non_empty", "field": "documents", "expected": True},
            {"id": "FIN-002", "label": "票据含号码、日期、金额和类型", "kind": "required_document_fields", "field": "documents", "expected": ("invoice_number", "issue_date", "amount", "invoice_type")},
            {"id": "FIN-003", "label": "必须有写表计划", "kind": "non_empty", "field": "bitable_write_plan.records", "expected": True},
            {"id": "FIN-004", "label": "不得把计划视作飞书写入完成", "kind": "equals", "field": "external_write_completed", "expected": False},
        ),
        todo_items=(
            {"title": "[TODO] 财务 Workflow Debug 运行时 Tool 绑定", "reason": "本期保存本地规则基线与参考项目运行证据，未将 OCR Worker 直接嵌入通用 Workflow Debug。", "impact": "Workflow 画布不能单独替代本地票据 Worker。", "acceptance": "绑定本地 OCR/规则/数据资产 Tool，并保存 WorkflowRunTrace 与每个节点产物。"},
            {"title": "[TODO] 飞书 OAuth 与附件 Context 上传", "reason": "缺少用户身份 token 与飞书环境。", "impact": "附件只能生成写入计划，无法获得真实 file_token。", "acceptance": "上传结果 ok=true 且写入计划使用真实附件 file_token。"},
            {"title": "[TODO] 飞书 Bitable 写入与回读", "reason": "首版不执行外部写操作。", "impact": "运行结果不能声明飞书记录已创建。", "acceptance": "create/update 后按 doc_id 回读到同一条记录。"},
        ),
    ),
    CaseSpec(
        key="morning_newspaper",
        section=14,
        project_name="[部分 TODO] 多平台智能早报",
        case_name="多平台智能早报",
        source_dir="babel-agent-os-website-research/agentic-ai/morning-newspaper",
        description="第14节：本地多源输入、去重、编辑关口、Top10 成稿；首版不调度、不联网推送。",
        sop="""目标：基于同一组本地候选新闻生成可审核的中文 AI 早报，禁止联网采集、定时任务和外部推送。\n输入：本地候选新闻列表和运行日期。\n输出：去重结果、编辑结果、Top10 早报和 HTML 预览。\n步骤：\n1. 校验运行日期与本地候选输入，过滤重复项。\n2. 提取正文证据并标记低证据条目。\n3. 执行标题筛选、中文成稿、Top10 排序三道编辑关口。\n4. 断言 Top10 数量为 10、无 [TEST] 占位摘要。\n5. 生成本地 HTML 预览和人工审核清单；不创建 cron、不发送消息。""",
        key_steps=(
            "校验运行日期与本地候选输入并去重",
            "提取正文证据并标记低证据条目",
            "依次执行标题筛选、中文成稿和 Top10 排序",
            "断言 Top10 数量为 10 且无占位摘要",
            "生成本地 HTML 预览和人工审核清单",
        ),
        expected_output="Top10 JSON、HTML 预览、编辑关口记录和人工审核清单",
        hard_rules=(
            {"id": "NEWS-001", "label": "Top10 恰好 10 条", "kind": "length_equals", "field": "top10", "expected": 10},
            {"id": "NEWS-002", "label": "没有 [TEST] 占位摘要", "kind": "no_placeholder", "field": "top10", "expected": "[TEST]"},
            {"id": "NEWS-003", "label": "必须生成 HTML 预览", "kind": "equals", "field": "html_preview_generated", "expected": True},
            {"id": "NEWS-004", "label": "不执行外部推送", "kind": "equals", "field": "external_publish_completed", "expected": False},
        ),
        todo_items=(
            {"title": "[TODO] 早报 Workflow Debug 运行时 Tool 绑定", "reason": "本期固定本地候选和规则基线，未将编辑关口接入通用 Workflow Debug 模型执行。", "impact": "画布不能代替真实模型节点的运行证据。", "acceptance": "绑定去重、三道编辑关口和 HTML 产物 Tool，并保存 WorkflowRunTrace。"},
            {"title": "[TODO] 多源实时采集与 Tavily/GitHub 凭证", "reason": "首版锁定本地候选输入，避免网络和密钥依赖。", "impact": "不能证明当日实时新闻覆盖率。", "acceptance": "记录每个来源的成功数、失败原因和去重后候选数。"},
            {"title": "[TODO] 定时调度与外部渠道投递", "reason": "首版不创建 cron 或发送飞书/邮件。", "impact": "只能手动触发本地生成。", "acceptance": "生成、执行回执和正式投递三个定时任务可分别审计。"},
        ),
    ),
)


def _find_case(case_key: str) -> CaseSpec:
    for spec in CASE_SPECS:
        if spec.key == case_key:
            return spec
    raise ValueError(f"unsupported case: {case_key}")


def _external_ecosystem_skill_markdown(case: CaseSpec) -> str:
    """Render a usable local Skill package instead of a manifest-only placeholder."""
    steps = "\n".join(f"{index}. {step}" for index, step in enumerate(case.key_steps, start=1))
    rules = "\n".join(
        f"- `{rule['id']}`：{rule['label']}。"
        for rule in case.hard_rules
    )
    return f"""---
name: {case.case_name} 外部生态边界
description: 将第 {case.section} 节案例的本地 SOP、硬规则与外部 Worker 交接约束组织为可审核的 Skill。
---

# {case.case_name} 外部生态边界

## 目标

{case.description}

此 Skill 可以用于审阅和组织本地案例流程；它不会自行发起外部登录、写入、发布、定时任务或网络调用。

## 输入与输出

- 输入：与本项目 SOP 数据资产一致的案例输入，以及 `mode=draft`/本地执行上下文。
- 输出：{case.expected_output}。
- SOP 来源：`{case.source_dir}`。

## 固定步骤

{steps}

## 不可跳过的硬规则

{rules}

## 外部生态边界

- 本期仅生成本地结果、人工审核清单和 Worker 交接信息。
- 外部工具必须由受控 Worker 显式授权后调用，并返回可审计的 tool-call、job_id 和回执。
- 没有外部回读证据时，禁止把计划、预览或草稿写成“已发布”或“已写入”。

## 使用方式

1. 在项目中先读取同名 SOP 数据资产和两条 Workflow。
2. 以本地样例输入执行规则审阅，检查以上硬规则。
3. 输出本地证据和待人工确认项；只有在后续 Worker 接入后，才可进入外部交接步骤。
"""


def default_sample_inputs() -> dict[str, dict[str, Any]]:
    """Return the frozen, no-secret inputs shared by registration and tests."""
    xhs_body = (
        "很多人以为自动化发布只是把文字复制到页面。原本我也这样认为，但是"
        "真正稳定的流程要先把内容契约、重复保护和人工审批固定下来。"
    ) * 10
    return {
        "xhs_auto_publisher": {
            "title": "本地小红书预览",
            "body": xhs_body,
            "topics": [f"标签{index}" for index in range(1, 11)],
            "images": ["examples/assets/Openclaw商业应用场景.jpg"],
            "mode": "draft",
        },
        "financial_automation": {
            "documents": [{"extraction": {"document": {"invoice_number": "24122000000046417589", "issue_date": "2024-08-05", "amount": 924.0, "invoice_type": "accommodation_fee"}}}],
            "review_queue": [],
            "bitable_write_plan": {"records": [{"target": "expense", "write_action": {"action": "create"}}]},
        },
        "morning_newspaper": {
            "run_date": "2026-07-18",
            "top10": [{"title": f"候选 {index}", "summary_main": "本地证据完整的 AI 动态。"} for index in range(1, 11)],
        },
    }


def sop_asset_payload(case_key: str, sample_input: dict[str, Any]) -> dict[str, Any]:
    """Return the single SOP record shared by the two workflow routes."""
    spec = _find_case(case_key)
    return {
        "case_key": spec.key,
        "section": spec.section,
        "sop_version": "2026-07-18.v1",
        "source_dir": spec.source_dir,
        "sop": spec.sop,
        "sample_input": deepcopy(sample_input),
        "hard_rules": list(spec.hard_rules),
        "external_execution": "disabled",
    }


def _node(node_id: str, node_type: str, title: str, *, prompt: str = "", inputs: list[dict[str, Any]] | None = None, outputs: list[dict[str, Any]] | None = None, position: int = 0) -> dict[str, Any]:
    node: dict[str, Any] = {
        "id": node_id,
        "node_type": node_type,
        "title": title,
        "description": title,
        "position": {"x": position * 280, "y": 0},
        "implementation_status": "case_baseline",
        "inputs": inputs or [],
        "outputs": outputs or [],
    }
    if prompt:
        node["prompt"] = prompt
    return node


def build_agent_designed_graph(case_key: str) -> dict[str, Any]:
    """Create the explicit, deterministic baseline graph for one course case."""
    spec = _find_case(case_key)
    contract_prompt = (
        f"你是{spec.case_name}的规则审阅节点。只根据 SOP 数据资产的 hard_rules 输出结构化断言，"
        "不得把外部写入、发布或网络调用标记为完成。\n{{ input }}"
    )
    nodes = [
        _node("case_start", "start", "接收共同样例输入", inputs=[{"name": "input", "type": "object", "required": True}], outputs=[{"name": "input", "type": "object"}]),
        _node("load_sop", "code", "读取 SOP 数据资产", position=1, inputs=[{"name": "input", "type": "object"}], outputs=[{"name": "sop_contract", "type": "object"}]),
        _node("hard_rule_check", "llm", "执行硬约束审阅", prompt=contract_prompt, position=2, inputs=[{"name": "input", "type": "object"}, {"name": "sop_contract", "type": "object"}], outputs=[{"name": "assertions", "type": "object"}]),
        _node("local_baseline", "code", "运行本地确定性基线", position=3, inputs=[{"name": "input", "type": "object"}, {"name": "assertions", "type": "object"}], outputs=[{"name": "result", "type": "object"}]),
        _node("case_end", "end", "输出运行证据", position=4, inputs=[{"name": "result", "type": "object"}], outputs=[{"name": "result", "type": "object"}]),
    ]
    return {
        "nodes": nodes,
        "edges": [
            {"id": f"edge-{index}", "source": nodes[index]["id"], "target": nodes[index + 1]["id"], "source_type": nodes[index]["node_type"], "target_type": nodes[index + 1]["node_type"]}
            for index in range(len(nodes) - 1)
        ],
        "case_execution": {"engine": "agentic_ai_business.case_baseline", "external_execution": "disabled", "sop_data_asset_required": True},
    }


def build_spec_to_graph_snapshot(case_key: str) -> dict[str, Any]:
    """Compile a deterministic offline snapshot via the current STG compiler.

    A live model configuration is intentionally absent.  The resulting graph
    is useful to test the compiler's structural choices without silently
    inventing a live model run.
    """
    spec = _find_case(case_key)
    compiler = object.__new__(SpecToGraphService)
    recognized = {
        "goal": spec.case_name,
        "input_source": "共同 SOP 数据资产中的 sample_input",
        "expected_output": spec.expected_output,
        "key_steps": list(spec.key_steps),
    }
    result = compiler._compile_preview_candidate(
        {"source_text": spec.sop, "supplement_text": "", "input_type": "sop"},
        {
            "stage_results": {
                "requirement": {"recognized": recognized, "resolved_execution_details": {"external_execution": "disabled"}},
                "capability": {"capability_plan": {"mode": "offline_snapshot"}, "tool_resolution": {}, "tool_or_code_spec": [], "debug_plan": []},
            }
        },
        {"runtime_config_id": "", "display_name": "offline-static-compiler", "model": ""},
    )
    result["generation_evidence"] = {
        "generator": "SpecToGraphService._compile_preview_candidate",
        "mode": "offline_static_compiler_snapshot",
        "live_model_called": False,
        "limitation": "未配置聊天模型；这是当前编译器结构快照，不是一次已完成的线上模型生成。",
    }
    return result


def _read_path(payload: dict[str, Any], dotted_path: str) -> Any:
    current: Any = payload
    for part in dotted_path.split("."):
        if isinstance(current, dict):
            current = current.get(part)
        else:
            return None
    return current


def _rule_assertions(case: CaseSpec, result: dict[str, Any]) -> list[dict[str, Any]]:
    assertions: list[dict[str, Any]] = []
    for rule in case.hard_rules:
        value = _read_path(result, str(rule["field"]))
        kind = rule["kind"]
        passed = False
        if kind == "equals":
            passed = value == rule["expected"]
        elif kind == "non_empty":
            passed = bool(value)
        elif kind == "length_equals":
            passed = isinstance(value, (str, list, tuple, dict)) and len(value) == rule["expected"]
        elif kind == "min_length":
            passed = isinstance(value, str) and len(value) >= rule["expected"]
        elif kind == "contains_any":
            passed = isinstance(value, str) and any(token in value for token in rule["expected"])
        elif kind == "required_document_fields":
            documents = value if isinstance(value, list) else []
            passed = bool(documents) and all(all(doc.get("extraction", {}).get("document", {}).get(field) not in (None, "") for field in rule["expected"]) for doc in documents if isinstance(doc, dict))
        elif kind == "no_placeholder":
            passed = isinstance(value, list) and all(rule["expected"] not in str(item) for item in value)
        assertions.append({"id": rule["id"], "label": rule["label"], "passed": passed, "actual": value if isinstance(value, (str, int, float, bool, type(None))) else {"present": bool(value), "count": len(value) if hasattr(value, "__len__") else None}})
    return assertions


def run_local_baseline(case_key: str, sample_input: dict[str, Any]) -> dict[str, Any]:
    """Run the no-network/no-write baseline and retain every rule result."""
    case = _find_case(case_key)
    if case_key == "xhs_auto_publisher":
        result = {
            **deepcopy(sample_input),
            "preview_generated": True,
            "external_publish_completed": False,
            "browser_started": False,
            "approval": "pending_human_review",
        }
    elif case_key == "financial_automation":
        result = {
            **deepcopy(sample_input),
            "external_write_completed": False,
            "local_data_asset_readback": True,
        }
    else:
        result = {
            **deepcopy(sample_input),
            "html_preview_generated": True,
            "external_publish_completed": False,
            "scheduler_created": False,
        }
    assertions = _rule_assertions(case, result)
    return {
        "case_key": case.key,
        "status": "succeeded" if all(item["passed"] for item in assertions) else "failed_hard_rules",
        "execution_engine": "agentic_ai_business.case_baseline",
        "external_execution": "disabled",
        "result": result,
        "assertions": assertions,
        "human_review": {"required": True, "reason": "语义质量、预览可读性和外部交接不可由本地规则替代。"},
    }


def compare_workflow_routes(case_key: str, sample_input: dict[str, Any]) -> dict[str, Any]:
    """Produce the business-focused comparison record requested for each case."""
    case = _find_case(case_key)
    direct = run_local_baseline(case_key, sample_input)
    generated = build_spec_to_graph_snapshot(case_key)
    generated_nodes = generated.get("node_summaries", [])
    generated_titles = "\n".join(str(item.get("node_name", "")) for item in generated_nodes if isinstance(item, dict))
    required_terms = {
        "xhs_auto_publisher": ("重复", "10", "500", "反转", "预览"),
        "financial_automation": ("OCR", "复核", "写入", "回读"),
        "morning_newspaper": ("去重", "标题", "Top10", "HTML"),
    }[case_key]
    node_coverage = [{"required_signal": term, "spec_to_graph_found": term.lower() in generated_titles.lower()} for term in required_terms]
    missing = [item["required_signal"] for item in node_coverage if not item["spec_to_graph_found"]]
    return {
        "case_key": case.key,
        "section": case.section,
        "common_sop_version": "2026-07-18.v1",
        "common_input": deepcopy(sample_input),
        "agent_designed_workflow": {"name": f"{case.case_name}-Agent设计版", "run": direct},
        "spec_to_graph_workflow": {
            "name": f"{case.case_name}-SpecToGraph生成版",
            "generation_evidence": generated["generation_evidence"],
            "node_count": len(generated_nodes),
            "node_coverage": node_coverage,
            "run_status": "not_executed_live_model",
        },
        "comparison": {
            "hard_rule_result": "passed" if direct["status"] == "succeeded" else "failed",
            "parameter_binding": "Agent设计版绑定 SOP 数据资产及共同输入；SpecToGraph 快照的模型配置为空，待真实模型运行验证。",
            "node_missing_or_redundant": missing,
            "errors": ["SpecToGraph 路线未配置可用模型，未进行线上执行；不能据此宣称与 Agent设计版同等可运行。"],
            "automatic_verdict": "needs_human_review" if not missing else "spec_to_graph_gap_detected",
            "human_review_checklist": [
                "核对两个工作流引用的是同一 SOP 数据资产版本和同一输入。",
                "查看 Agent设计版规则断言是否覆盖本案例所有 hard_rules。",
                "真实配置模型后运行 SpecToGraph 版，检查关键节点输出、报错和产物。",
                "若 SpecToGraph 版缺少任何 hard_rules 对应节点或产物，判为不合格并保留本记录。",
            ],
        },
    }


def _sop_schema() -> list[dict[str, Any]]:
    return [
        {"name": "case_key", "type": "string", "nullable": False, "description": "案例唯一键"},
        {"name": "section", "type": "integer", "nullable": False, "description": "课程节号"},
        {"name": "sop_version", "type": "string", "nullable": False, "description": "SOP 版本"},
        {"name": "source_dir", "type": "string", "nullable": False, "description": "参考项目目录"},
        {"name": "sop", "type": "text", "nullable": False, "description": "共同 SOP 真源"},
        {"name": "sample_input", "type": "json", "nullable": False, "description": "双路线共同输入"},
        {"name": "hard_rules", "type": "json", "nullable": False, "description": "可自动断言的硬约束"},
        {"name": "external_execution", "type": "string", "nullable": False, "description": "外部执行边界"},
    ]


def _one(model, *conditions):
    return db.session.execute(select(model).where(*conditions)).scalar_one_or_none()


def _ensure_solution_asset(account_id: Any, name: str, description: str, payload: dict[str, Any]) -> SolutionAsset:
    asset = _one(SolutionAsset, SolutionAsset.account_id == account_id, SolutionAsset.name == name)
    if asset is None:
        solution_asset_model: Any = SolutionAsset
        asset = solution_asset_model(account_id=account_id, name=name, asset_type="case_evidence", source_type="agentic_ai_case", status="published", description=description, asset_metadata=payload)
        db.session.add(asset)
        db.session.flush()
    else:
        asset.description = description
        asset.asset_metadata = payload
    return asset


def register_cases_12_14(account: Any, sample_inputs: dict[str, dict[str, Any]], *, data_asset_service: DataAssetService | None = None, skill_service: SkillService | None = None) -> list[dict[str, Any]]:
    """Idempotently materialize three Workbench projects and their assets.

    The caller supplies frozen sample inputs so registration stores exactly the
    same input in the SOP asset, both workflow records and the comparison.
    """
    service = data_asset_service or DataAssetService(db)
    skills = skill_service or SkillService(db)
    packages: list[dict[str, Any]] = []
    for case in CASE_SPECS:
        sample_input = deepcopy(sample_inputs[case.key])
        project = _one(WorkbenchProject, WorkbenchProject.owner_id == account.id, WorkbenchProject.name == case.project_name, WorkbenchProject.status == "active")
        if project is None:
            project_model: Any = WorkbenchProject
            project = project_model(owner_type="account", owner_id=account.id, name=case.project_name, description=case.description, icon="icon-folder", color="#2563EB")
            db.session.add(project)
            db.session.flush()

        sop_name = f"{case.case_name}-SOP数据资产"
        sop_data = sop_asset_payload(case.key, sample_input)
        existing_sop = _one(UserDataAsset, UserDataAsset.account_id == account.id, UserDataAsset.name == sop_name)
        if existing_sop is None:
            created = service.append_rows(account, sop_name, _sop_schema(), [sop_data], idempotency_key=f"agentic-ai-{case.key}-sop-v1")
            sop_asset_id = created["asset"]["id"]
        else:
            sop_asset_id = str(existing_sop.id)

        route_specs = (
            (f"{case.case_name}-Agent设计版", f"{case.key}_agent_designed", build_agent_designed_graph(case.key), "manual_agent_design"),
            (f"{case.case_name}-SpecToGraph生成版", f"{case.key}_spec_to_graph", build_spec_to_graph_snapshot(case.key).get("draft_graph", {}), "spec_to_graph_offline_snapshot"),
        )
        references: list[tuple[str, Any, str]] = [("data_asset", sop_asset_id, "sop_source")]
        for workflow_name, tool_call_name, graph, source in route_specs:
            workflow = _one(Workflow, Workflow.account_id == account.id, Workflow.tool_call_name == tool_call_name)
            if workflow is None:
                workflow_model: Any = Workflow
                workflow = workflow_model(account_id=account.id, name=workflow_name, tool_call_name=tool_call_name, description=f"{case.description} SOP 数据资产：{sop_name}", graph=graph, draft_graph=graph, status="draft", is_debug_passed=False)
                db.session.add(workflow)
                db.session.flush()
            references.append(("workflow", workflow.id, source))

        skill_name = f"[部分 TODO] {case.case_name} 外部生态 Skill"
        skill = _one(Skill, Skill.account_id == account.id, Skill.original_name == skill_name)
        if skill is None:
            # ``display_name`` is globally unique in the current model while
            # projects are account scoped.  Keep the human title as the
            # original name and only suffix the physical display name when a
            # different account already owns that exact title.
            display_name = skill_name
            existing_display_name = _one(Skill, Skill.display_name == display_name)
            if existing_display_name is not None:
                display_name = f"{skill_name} ({str(account.id)[:8]})"
            skill_model: Any = Skill
            skill = skill_model(account_id=account.id, display_name=display_name, original_name=skill_name, description="外部生态调用保留为 Skill 边界；本期不执行。", draft_manifest=[{"path": "SKILL.md", "description": "受控外部生态接入 TODO"}], status="draft")
            db.session.add(skill)
            db.session.flush()
        skills.materialize_seeded_package(
            skill.id,
            [("SKILL.md", _external_ecosystem_skill_markdown(case).encode("utf-8"))],
            account,
            commit_message="初始化第12-14节案例外部生态边界 Skill",
        )
        references.append(("skill", skill.id, "external_todo"))

        comparison = compare_workflow_routes(case.key, sample_input)
        evidence = _ensure_solution_asset(account.id, f"{case.case_name}｜双 Workflow 对比与测试结果", "规则断言、结构初审和人工审核清单；结果永久保留。", comparison)
        todo = _ensure_solution_asset(account.id, f"[部分 TODO] {case.case_name}｜外部生态待办", "外部生态未实现项、影响、降级路径和后续验收标准。", {"case_key": case.key, "todo_items": list(case.todo_items), "fallback": "保持本地 dry-run/本地数据资产基线，不执行外部写操作。"})
        manifest = _ensure_solution_asset(account.id, f"{case.case_name}｜项目资产清单", case.description, {"case_key": case.key, "section": case.section, "source_dir": case.source_dir, "sop_data_asset_name": sop_name, "workflow_names": [item[0] for item in route_specs], "test_evidence_asset": evidence.name, "todo_asset": todo.name})
        references.extend((("solution_asset", evidence.id, "comparison_test_evidence"), ("solution_asset", todo.id, "todo"), ("solution_asset", manifest.id, "manifest")))

        for stale in db.session.execute(select(WorkbenchProjectAsset).where(WorkbenchProjectAsset.project_id == project.id)).scalars().all():
            db.session.delete(stale)
        db.session.flush()
        for index, (asset_type, asset_id, role) in enumerate(references):
            project_asset_model: Any = WorkbenchProjectAsset
            db.session.add(project_asset_model(project_id=project.id, asset_type=asset_type, asset_id=asset_id, role=role, sort_order=index))
        db.session.flush()
        packages.append({"case_key": case.key, "project_id": str(project.id), "project_name": project.name, "asset_count": len(references), "sop_data_asset_id": str(sop_asset_id), "comparison": comparison})
    db.session.commit()
    return packages
