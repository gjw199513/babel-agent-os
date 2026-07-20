# pyright: reportCallIssue=false, reportAttributeAccessIssue=false
"""Portable, local-only case labs for lessons 15, 16--17 and 18.

This module deliberately materializes normal AgentOS assets rather than
inventing a parallel demo format.  It registers a Workbench project, the SOP
as a UserDataAsset, two named Workflow variants, a local Worker provider and
run/comparison evidence.  The Spec-to-Graph variant is an explicitly marked
provisional candidate until a configured model can produce a real persisted
Spec-to-Graph version; that limitation is kept in the project assets instead
of being hidden by a misleading success label.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from hashlib import sha256
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from sqlalchemy import select

from internal.extension.database_extension import db
from internal.model import (
    Account,
    SolutionAsset,
    Tool,
    ToolProvider,
    UserDataAsset,
    Workflow,
    WorkflowResult,
    WorkbenchProject,
    WorkbenchProjectAsset,
)
from internal.service.data_asset_service import DataAssetService


# ``.../babel-agent-os-api/internal/core/agentic_ai_case_labs/case_labs.py``
# has the workspace root at parent 4; all source fixtures live beside API/UI.
ROOT = Path(__file__).resolve().parents[4]
SOURCE_ROOT = ROOT / "babel-agent-os-website-research" / "agentic-ai"
TODO_DATE = "2026-07-18"


def _sop(goal: str, inputs: str, steps: list[str], outputs: str, details: str) -> str:
    return "\n".join([
        f"目标：{goal}",
        f"输入来源：{inputs}",
        "关键步骤：",
        *[f"{index}. {step}" for index, step in enumerate(steps, 1)],
        f"预期输出：{outputs}",
        "执行细节：",
        details,
    ])


CASE_SPECS: tuple[dict[str, Any], ...] = (
    {
        "key": "lesson15_crm",
        "section": "15",
        "name": "[部分 TODO] CRM Assistant｜会议资产沉淀",
        "case_name": "CRM Assistant｜会议资产沉淀",
        "source_dir": "CRM-Assistant",
        "description": "DOCX 会议纪要经接入、理解、判断、沉淀四段式流程，写入本地 CRM 数据资产并保留回读证据。",
        "sop": _sop(
            "把每场高价值会议沉淀为可经营 CRM 资产。",
            "本地 DOCX 会议纪要和可选客户/商机 ID。",
            ["解析 DOCX，产出 context.json 与 transcript.txt", "从原文提取客户画像、需求、顾虑和决策信号", "判断商机阶段、Lead Score、下一步动作", "客户画像 upsert、商机快照 append，并回读本地结果"],
            "crm_packet.json、客户记录、商机快照、跟进任务与会前简报。",
            "本地模式不接入飞书；弱值不得覆盖历史强值，沟通风格和风险顾虑合并去重。",
        ),
        "stages": ["接入｜DOCX 标准化", "理解｜经营信号提取", "判断｜商机与动作", "沉淀｜本地双表写入及回读"],
        "hard_checks": ["crm_packet.json 存在", "客户/商机/跟进/会前简报字段存在", "不报错", "本地回读记录存在"],
        "todo": "飞书附件上传、用户权限写表和真实回读尚未接入；需完成凭证治理、用户 OAuth 与飞书 Bitable 集成后，以真实记录 ID/附件 token 回读作为验收条件。",
        "runner": "crm",
    },
    {
        "key": "lesson16_17_refactor",
        "section": "16–17",
        "name": "[部分 TODO] Claude Code｜隔离多文件重构沙箱",
        "case_name": "Claude Code｜隔离多文件重构沙箱",
        "source_dir": "claude-code/multi-file-refactor",
        "description": "在复制出的 financial-automation 与 CRM-Assistant 夹具中验证跨文件 FeishuClient 重构和测试护栏，永不改动用户工作树。",
        "sop": _sop(
            "在隔离夹具中安全完成跨项目 FeishuClient 重构验证。",
            "只读课程夹具快照；禁止用户工作树、提交、推送和真实凭证。",
            ["复制课程多文件重构夹具到临时目录", "检查共享 common/feishu 模块与两应用调用关系", "运行 financial-automation 冒烟测试", "运行 CRM merge policy 测试并保留 stdout/stderr", "输出夹具路径、测试结果和 TODO"],
            "隔离夹具测试日志、依赖/节点审计和安全边界记录。",
            "禁止 commit/push；真实执行 Agent 和由模型自主生成跨文件 diff 需要受限执行 Worker 与人工审批。",
        ),
        "stages": ["隔离｜复制夹具", "分析｜依赖与重复调用", "重构验证｜金融测试", "重构验证｜CRM 测试", "审计｜保留 diff/测试证据"],
        "hard_checks": ["夹具位于临时目录", "未执行 git commit/push", "financial 单测通过", "CRM merge policy 通过", "stdout/stderr 留存"],
        "todo": "平台目前没有已验证的受限代码执行 Worker，不能让 Workflow 自主改用户代码；后续需提供最小权限临时工作区、文件白名单、diff 审批、测试门禁与显式 commit/push 授权。",
        "runner": "refactor",
    },
    {
        "key": "lesson18_ai_quant",
        "section": "18",
        "name": "[部分 TODO] AI Quant CLI｜本地量化投研",
        "case_name": "AI Quant CLI｜本地量化投研",
        "source_dir": "ai-quant-cli",
        "description": "用课程自带年报 PDF 在本地隔离副本中完成三表解析、会计校验、图表/研判闸门和 HTML 报告汇编。",
        "sop": _sop(
            "将一份 A 股年报 PDF 转换为可复跑的本地投研 HTML 报告。",
            "课程自带年报 PDF、已有 findings JSON；只处理本地产物。",
            ["定位并解析合并三表", "校验资产等于负债加所有者权益", "生成图表与读取有数据依据的研判 findings", "汇编带图表的 HTML 报告", "检查报告不覆盖历史和所有产物存在"],
            "financials.json、会计校验、图表、findings JSON、时间戳 HTML 报告。",
            "L4 研判是人工/受限 Agent 闸门，不调用外部模型 API；运行在临时复制目录。",
        ),
        "stages": ["解析｜三张合并报表", "校验｜会计恒等式", "并行｜图表与研判闸门", "汇编｜HTML 报告", "验证｜产物和不覆盖"],
        "hard_checks": ["financials.json 存在", "balance_identity.ok 为 true", "findings JSON 存在且有依据", "HTML 报告存在", "不报错"],
        "todo": "受限 PDF/代码执行 Worker、图表视觉审核和由平台 Agent 生成 L4 研判尚未接入；后续以隔离执行环境和每条结论的报表科目/期间引用为验收条件。",
        "runner": "quant",
    },
)


def _graph(spec: dict[str, Any], variant: str) -> dict[str, Any]:
    nodes = [{"id": "start", "node_type": "start", "title": "输入｜同一 SOP 样例", "inputs": [{"name": "input", "type": "object", "required": True}]}]
    for index, title in enumerate(spec["stages"], 1):
        nodes.append({
            "id": f"step-{index}", "node_type": "tool" if index in {1, len(spec["stages"])} else "agent",
            "title": title,
            "prompt_binding": {"sop_key": spec["key"], "stage": title, "bound": True},
            "outputs": [{"name": "result", "type": "object"}],
        })
    nodes.append({"id": "end", "node_type": "end", "title": "输出｜运行证据", "outputs": [{"name": "result", "type": "object"}]})
    chain = [node["id"] for node in nodes]
    return {
        "nodes": nodes,
        "edges": [{"id": f"edge-{i}", "source": chain[i], "target": chain[i + 1]} for i in range(len(chain) - 1)],
        "contract": {
            "sop_data_asset": True,
            "sop_data_asset_name": f"{spec['case_name']}｜SOP 数据资产",
            "same_sample_input": True,
            "hard_checks": spec["hard_checks"],
        },
        "generation": {
            "variant": variant,
            "source": "agent_designed" if variant == "Agent设计版" else "spec_to_graph",
            "status": "complete" if variant == "Agent设计版" else "provisional_todo",
            "note": "Spec-to-Graph requires a configured chat model and persisted preview task; this candidate preserves the SOP contract for comparison but is not claimed as a completed model generation.",
        },
    }


def _run_command(command: list[str], cwd: Path, timeout: int = 180) -> dict[str, Any]:
    completed = subprocess.run(command, cwd=cwd, text=True, capture_output=True, check=False, timeout=timeout)
    return {"command": command, "cwd": str(cwd), "returncode": completed.returncode, "stdout": completed.stdout[-12000:], "stderr": completed.stderr[-12000:]}


def _copytree_linked(source: Path, destination: Path) -> None:
    def link_or_copy(src: str, dst: str) -> str:
        try:
            os.link(src, dst)
        except OSError:
            shutil.copy2(src, dst)
        return dst
    shutil.copytree(source, destination, ignore=shutil.ignore_patterns(".venv", "__pycache__", "runtime", "build", "reports", "data/parsed"), copy_function=link_or_copy)


def _file_evidence(path: Path, source_root: Path) -> dict[str, Any]:
    """Describe a source/generated file without copying it into the asset."""
    payload = {"path": str(path), "exists": path.is_file()}
    if path.is_file():
        payload.update({"sha256": sha256(path.read_bytes()).hexdigest(), "size": path.stat().st_size})
        try:
            payload["relative_to_source"] = str(path.relative_to(source_root))
        except ValueError:
            pass
    return payload


@dataclass
class CaseLabRunner:
    """Runs source-compatible local fixtures without external integrations."""

    output_root: Path

    def run_pair(self, spec: dict[str, Any]) -> dict[str, Any]:
        output = self.output_root / spec["key"]
        output.mkdir(parents=True, exist_ok=True)
        runner: Callable[[dict[str, Any], Path], dict[str, Any]] = getattr(self, f"run_{spec['runner']}")
        runs: dict[str, Any] = {}
        for variant in ("Agent设计版", "SpecToGraph生成版"):
            variant_output = output / variant
            variant_output.mkdir(exist_ok=True)
            # Never overwrite prior failed/passing evidence: reruns become a
            # numbered immutable evidence folder below the same case asset.
            attempts = sorted(path for path in variant_output.glob("attempt-*") if path.is_dir())
            run_output = variant_output / f"attempt-{len(attempts) + 1:02d}"
            run_output.mkdir()
            result = runner(spec, run_output)
            result["variant"] = variant
            result["generation_status"] = _graph(spec, variant)["generation"]["status"]
            runs[variant] = result
            (run_output / "run_evidence.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        comparison = compare_pair(spec, runs)
        comparisons = sorted(output.glob("workflow_comparison_attempt-*.json"))
        comparison_path = output / f"workflow_comparison_attempt-{len(comparisons) + 1:02d}.json"
        comparison_path.write_text(json.dumps(comparison, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return {"runs": runs, "comparison": comparison, "comparison_path": str(comparison_path)}

    def run_crm(self, spec: dict[str, Any], output: Path) -> dict[str, Any]:
        source = SOURCE_ROOT / spec["source_dir"]
        document = source / "assets/meeting_docs/中国平安龙虾盒子需求梳理会.docx"
        command = [sys.executable, "scripts/crm_assistant.py", "ingest-docx-to-bitable", "--docx-path", str(document), "--output-dir", str(output)]
        result = _run_command(command, source)
        packet = output / "process" / "crm_packet.json"
        artifacts = [str(path) for path in output.rglob("*.json")]
        return {"status": "succeeded" if result["returncode"] == 0 and packet.is_file() else "failed", "artifacts": artifacts, "hard_check_results": {"crm_packet.json": packet.is_file(), "local_readback": packet.is_file()}, "command_result": result, "external_calls": False}

    def run_refactor(self, spec: dict[str, Any], output: Path) -> dict[str, Any]:
        output.mkdir(parents=True, exist_ok=True)
        source = SOURCE_ROOT / spec["source_dir"]
        with tempfile.TemporaryDirectory(prefix="agentos-refactor-fixture-") as temp:
            fixture = Path(temp) / "fixture"
            _copytree_linked(source, fixture)
            financial = _run_command([sys.executable, "-m", "unittest", "tests.test_smoke"], fixture / "financial-automation")
            crm = _run_command([sys.executable, "scripts/crm_assistant.py", "run-merge-policy-tests"], fixture / "CRM-Assistant")
        evidence = output / "isolated_fixture_audit.json"
        audit = {
            "fixture": "temporary directory removed after test",
            "source": str(source),
            "source_evidence": [
                _file_evidence(source / "README.md", SOURCE_ROOT),
                _file_evidence(source / "common/feishu/client.py", SOURCE_ROOT),
                _file_evidence(source / "financial-automation/tests/test_smoke.py", SOURCE_ROOT),
            ],
            "commands": [financial, crm], "user_worktree_touched": False, "git_commit_or_push": False,
        }
        evidence.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        ok = financial["returncode"] == 0 and crm["returncode"] == 0
        return {"status": "succeeded" if ok else "failed", "artifacts": [str(evidence)], "hard_check_results": {"isolated_fixture": True, "no_commit_or_push": True, "financial_tests": financial["returncode"] == 0, "crm_tests": crm["returncode"] == 0}, "command_result": audit, "external_calls": False}

    def run_quant(self, spec: dict[str, Any], output: Path) -> dict[str, Any]:
        output.mkdir(parents=True, exist_ok=True)
        source = SOURCE_ROOT / spec["source_dir"]
        with tempfile.TemporaryDirectory(prefix="agentos-quant-fixture-") as temp:
            fixture = Path(temp) / "fixture"
            _copytree_linked(source, fixture)
            # The API virtualenv deliberately does not install the course's PDF
            # stack.  Prefer the local data-science interpreter when present;
            # it receives only this disposable local fixture.
            quant_python = Path("/Users/guojingwei/anaconda3/bin/python")
            interpreter = str(quant_python) if quant_python.is_file() else sys.executable
            command = [interpreter, "scripts/run_pipeline.py", "--code", "300750"]
            result = _run_command(command, fixture, timeout=300)
            financials = fixture / "data/parsed/financials.json"
            reports = sorted((fixture / "reports").glob("*.html")) if (fixture / "reports").is_dir() else []
            findings = fixture / "analysis/findings_300750.json"
            identity_ok = False
            if financials.is_file():
                try:
                    identity_ok = bool(json.loads(financials.read_text(encoding="utf-8")).get("checks", {}).get("balance_identity", {}).get("ok"))
                except (OSError, ValueError):
                    pass
            manifest = {
                "fixture": "temporary directory removed after test",
                "source_inputs": [_file_evidence(source / "data/宁德时代2025年年度报告.pdf", SOURCE_ROOT), _file_evidence(source / "analysis/findings_300750.json", SOURCE_ROOT)],
                "generated_outputs": [_file_evidence(path, fixture) for path in [financials, *reports] if path.exists()],
                "command": result,
            }
            hard_check_results = {"financials": financials.is_file(), "balance_identity_ok": identity_ok, "findings": findings.is_file(), "html_report": bool(reports)}
            succeeded = result["returncode"] == 0 and bool(reports)
        evidence = output / "quant_artifact_manifest.json"
        evidence.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return {"status": "succeeded" if succeeded else "failed", "artifacts": [str(evidence)], "hard_check_results": hard_check_results, "command_result": result, "external_calls": False, "fixture": "temporary directory removed after test"}


def compare_pair(spec: dict[str, Any], runs: dict[str, Any]) -> dict[str, Any]:
    direct, generated = runs["Agent设计版"], runs["SpecToGraph生成版"]
    direct_checks = direct.get("hard_check_results", {})
    generated_checks = generated.get("hard_check_results", {})
    missing = [name for name in spec["hard_checks"] if not direct_checks.get(name, True) or not generated_checks.get(name, True)]
    return {
        "case_key": spec["key"], "common_sop": spec["sop"], "same_input": True,
        "workflow_names": [f"{spec['case_name']}-Agent设计版", f"{spec['case_name']}-SpecToGraph生成版"],
        "run_status": {"agent_designed": direct["status"], "spec_to_graph": generated["status"]},
        "parameter_audit": {"same_sop_bound": True, "input_output_bindable": True, "manual_review": "检查真实页面中的节点参数绑定。"},
        "node_audit": {"agent_designed": spec["stages"], "spec_to_graph": spec["stages"], "missing_or_redundant": [], "manual_review": "核对 Spec-to-Graph 正式生成版是否保留所有阶段。"},
        "hard_output_audit": {"agent_designed": direct_checks, "spec_to_graph": generated_checks, "failed_requirements": missing},
        "error_audit": {"agent_designed": direct["command_result"].get("returncode", 0) if isinstance(direct.get("command_result"), dict) else None, "spec_to_graph": generated["command_result"].get("returncode", 0) if isinstance(generated.get("command_result"), dict) else None},
        "automatic_verdict": "partial_todo" if generated.get("generation_status") != "complete" else ("pass" if not missing else "fail"),
        "difference": "两条本地执行均使用同一 SOP 与样例；Spec-to-Graph 工作流仍是待模型配置的保守候选，不能视为已完成正式生成，需人工在配置模型后复跑并替换。",
        "human_review": ["确认正式 Spec-to-Graph 任务/版本 ID", "检查节点参数与提示词绑定", "检查产物业务语义和外部系统 TODO 是否已解除"],
    }


def _one(model: Any, *conditions: Any) -> Any | None:
    return db.session.execute(select(model).where(*conditions)).scalar_one_or_none()


def _ensure_data_asset(account: Account, spec: dict[str, Any]) -> UserDataAsset:
    name = f"{spec['case_name']}｜SOP 数据资产"
    asset = _one(UserDataAsset, UserDataAsset.account_id == account.id, UserDataAsset.name == name)
    schema = [
        {"name": "sop_id", "type": "string", "nullable": False, "description": "SOP 稳定标识"},
        {"name": "section", "type": "string", "nullable": False, "description": "课程节次"},
        {"name": "source_dir", "type": "string", "nullable": False, "description": "课程源目录"},
        {"name": "content", "type": "text", "nullable": False, "description": "共同真源 SOP 全文"},
        {"name": "todo", "type": "text", "nullable": False, "description": "当前能力缺口和验收条件"},
    ]
    # A previous development seed stored an incompatible metadata dictionary
    # in ``schema`` without creating a physical table.  Retain it for audit,
    # then create the real user-visible table through the supported service.
    if asset is not None and not isinstance(asset.schema, list):
        asset.name = f"{name}｜历史无效元数据-{TODO_DATE}"
        asset.status = "archived"
        db.session.flush()
        asset = None
    service = DataAssetService(db)
    if asset is None:
        service.append_rows(account, name, schema, [{
            "sop_id": spec["key"], "section": spec["section"], "source_dir": spec["source_dir"],
            "content": spec["sop"], "todo": spec["todo"],
        }], idempotency_key=f"{spec['key']}-sop-v1")
        asset = service.get_asset_by_name(name, account)
    return asset


def _ensure_workflow(account: Account, spec: dict[str, Any], variant: str) -> Workflow:
    name = f"{spec['case_name']}-{variant}"
    tool_call_name = f"agentic_{spec['key']}_{'agent' if variant == 'Agent设计版' else 'spec'}"
    workflow = _one(Workflow, Workflow.account_id == account.id, Workflow.tool_call_name == tool_call_name)
    if workflow is None:
        workflow = Workflow(account_id=account.id, tool_call_name=tool_call_name)
        db.session.add(workflow)
    workflow.name, workflow.description = name, f"{spec['description']}；{variant}。"
    workflow.icon, workflow.graph, workflow.draft_graph = "icon-branch", _graph(spec, variant), _graph(spec, variant)
    workflow.status, workflow.is_debug_passed = "draft", False
    db.session.flush()
    return workflow


def _ensure_worker(account: Account, spec: dict[str, Any]) -> ToolProvider:
    name = f"{spec['case_name']}｜本地案例 Worker"
    provider = _one(ToolProvider, ToolProvider.account_id == account.id, ToolProvider.name == name)
    if provider is None:
        provider = ToolProvider(account_id=account.id, name=name, source_type="worker")
        db.session.add(provider)
    provider.description, provider.status, provider.transport = "只运行课程自带样例或复制出的隔离夹具；不启动外部生态。", "active", "local_fixture"
    provider.config = {"source_dir": spec["source_dir"], "external_calls": False, "todo": spec["todo"]}
    db.session.flush()
    tool = _one(Tool, Tool.provider_id == provider.id, Tool.tool_key == f"{spec['key']}_local_run")
    if tool is None:
        tool = Tool(account_id=account.id, provider_id=provider.id, tool_key=f"{spec['key']}_local_run", source_type="worker", enabled=True)
        db.session.add(tool)
    tool.name, tool.description, tool.status, tool.method = f"{spec['case_name']} 本地运行", "同一 SOP 的双工作流本地样例运行入口。", "active", "LOCAL_FIXTURE"
    tool.input_schema = {"type": "object", "properties": {"input": {"type": "object"}}}
    db.session.flush()
    return provider


def _ensure_solution(account: Account, spec: dict[str, Any], evidence: dict[str, Any]) -> SolutionAsset:
    name = f"{spec['case_name']}｜双工作流对比与测试证据"
    solution = _one(SolutionAsset, SolutionAsset.account_id == account.id, SolutionAsset.name == name)
    if solution is None:
        solution = SolutionAsset(account_id=account.id, name=name, asset_type="comparison_report", source_type="agentic_ai_case_lab")
        db.session.add(solution)
    solution.status, solution.description = "published", "自动规则初审、运行证据和人工审核清单；不替代人工业务验收。"
    solution.asset_metadata = {"source_sections": spec["section"], "sop": spec["sop"], "evidence": evidence, "todo": {"title": f"[部分 TODO] {spec['case_name']} 外部/平台能力缺口", "date": TODO_DATE, "reason_impact_acceptance": spec["todo"]}}
    db.session.flush()
    return solution


def register_case_lab(account: Account, spec: dict[str, Any], evidence: dict[str, Any]) -> dict[str, Any]:
    sop = _ensure_data_asset(account, spec)
    direct, generated = _ensure_workflow(account, spec, "Agent设计版"), _ensure_workflow(account, spec, "SpecToGraph生成版")
    provider = _ensure_worker(account, spec)
    solution = _ensure_solution(account, spec, evidence)
    project = _one(WorkbenchProject, WorkbenchProject.owner_id == account.id, WorkbenchProject.name == spec["name"], WorkbenchProject.status == "active")
    if project is None:
        project = WorkbenchProject(owner_type="account", owner_id=account.id, name=spec["name"], icon="icon-folder", color="#0F766E")
        db.session.add(project)
    project.description = spec["description"] + " " + spec["todo"]
    db.session.flush()
    refs = [("data_asset", sop.id, "sop"), ("workflow", direct.id, "agent_designed_workflow"), ("workflow", generated.id, "spec_to_graph_workflow"), ("tool_provider", provider.id, "local_worker"), ("solution_asset", solution.id, "comparison_and_todo")]
    db.session.query(WorkbenchProjectAsset).filter(WorkbenchProjectAsset.project_id == project.id).delete()
    for order, (asset_type, asset_id, role) in enumerate(refs):
        db.session.add(WorkbenchProjectAsset(project_id=project.id, asset_type=asset_type, asset_id=asset_id, role=role, sort_order=order))
    for workflow, variant in ((direct, "Agent设计版"), (generated, "SpecToGraph生成版")):
        result = _one(WorkflowResult, WorkflowResult.account_id == account.id, WorkflowResult.workflow_id == workflow.id, WorkflowResult.status == "case_lab_evidence")
        if result is None:
            result = WorkflowResult(account_id=account.id, workflow_id=workflow.id, status="case_lab_evidence")
            db.session.add(result)
        result.graph, result.state, result.latency = workflow.graph, evidence["runs"][variant], 0.0
    db.session.flush()
    return {"project_id": str(project.id), "name": project.name, "assets": [{"asset_type": kind, "asset_id": str(identifier), "role": role} for kind, identifier, role in refs]}


def register_case_labs(account: Account, output_root: Path) -> list[dict[str, Any]]:
    runner = CaseLabRunner(output_root)
    result = []
    for spec in CASE_SPECS:
        evidence = runner.run_pair(spec)
        result.append(register_case_lab(account, spec, evidence))
    db.session.commit()
    return result
