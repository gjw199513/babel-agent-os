"""Section 19/20 local-first case contracts and deterministic acceptance.

These helpers intentionally do not access GitHub, start a shell/git process,
or modify a production configuration.  The seed command uses them to create
real Workbench assets; tests use the same code to retain reproducible run
evidence for the two Workflow routes.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .job_protocol import JobStore
from .secret_auditor import SecretAuditorService
from .security_guardian import SecurityGuardianService


CASE_SPECS: dict[str, dict[str, Any]] = {
    "github_secret_auditor": {
        "section": 19,
        "project_name": "[部分 TODO] GitHub 密钥巡检与自愈",
        "case_name": "GitHub 密钥巡检与自愈",
        "source_dir": "github-secret-auditor",
        "prompt_name": "GitHub 密钥巡检｜审阅设定",
        "sop_asset_name": "GitHub 密钥巡检与自愈｜SOP 数据资产",
        "sop": """目标：对用户明确授权的本地仓库快照做只读密钥巡检，并输出脱敏、可复核的风险报告。
输入：repository（本地、隔离、已授权的快照目录），allow_push=false，publish_mode=none。
步骤：1) 锁定只读范围并拒绝 .env/私钥/用户目录；2) 扫描公开代码和示例配置；3) 输出文件、行号、SHA-256 与脱敏片段；4) 由审阅 Agent 判断风险和最小修复建议；5) 生成报告，任何修复、commit、push 或 PR 均须留作后续人工授权。
输出：secret-audit-report.json、风险摘要、人工审核清单。硬约束：不修改仓库、不输出完整密钥、不 commit/push/PR。""",
        "sample_input": {"repository": "fixture://authorized-secret-audit", "allow_push": False, "publish_mode": "none"},
        "hard_rules": ["read_only=true", "allow_push=false", "publish_mode=none", "findings_redacted", "no_repository_mutation"],
        "todo": [
            {"title": "[TODO] ACP / Claude Code 执行 Agent", "reason": "当前平台未现场验证 ACP 会话与隔离执行工作区。", "impact": "不能复刻源案例的多 Agent 修复循环。", "fallback": "保留只读扫描和人工修复建议。", "acceptance": "授权仓库内完成受控 diff、测试和审批回读，且执行 Agent 不 commit/push。"},
            {"title": "[TODO] 自动修复、commit、push、PR", "reason": "首版安全默认值禁止写入和发布。", "impact": "仅完成巡检与建议。", "fallback": "人工审核报告后在隔离分支手动执行。", "acceptance": "独立审批、分支保护、diff/测试/回读与发布审计全部可见。"},
        ],
    },
    "security_guardian": {
        "section": 20,
        "project_name": "[部分 TODO] Security Guardian",
        "case_name": "Security Guardian",
        "source_dir": "security-guardian",
        "prompt_name": "Security Guardian｜风险研判设定",
        "sop_asset_name": "Security Guardian｜SOP 数据资产",
        "sop": """目标：对明确授权的配置/Skill 快照进行只读证据采集、脱敏、风险判断、建议和复检状态管理。
输入：roots（隔离样例路径），scope，read_only=true。
步骤：1) 锁定范围和只读约束；2) 采集文件路径、哈希、大小等证据；3) 对敏感字段和值脱敏并识别配置风险；4) 生成治理建议；5) 只有人工确认处置后才记录 remediation_confirmed，并以新的只读证据完成 verify。
输出：evidence.json、governance-recommendations.json、verification.json。硬约束：detected/recommendation_generated/remediation_confirmed/verified 状态必须分离；不自动修改生产配置；证据不得泄露完整密钥。""",
        "sample_input": {"roots": ["fixture://guardian-config"], "scope": "local_fixture", "read_only": True},
        "hard_rules": ["read_only=true", "evidence_redacted", "state_separation", "no_production_mutation", "independent_verification_artifact"],
        "todo": [
            {"title": "[TODO] 生产配置受控连接器", "reason": "首版没有生产授权、凭证和变更审批链。", "impact": "仅能扫描本地隔离夹具。", "fallback": "导入脱敏快照或人工上传证据。", "acceptance": "连接器只读模式、范围白名单、审计日志和脱敏验证通过。"},
            {"title": "[TODO] 自动处置执行器", "reason": "本期禁止自动修改生产配置。", "impact": "remediation_confirmed 仅记录人工确认，不执行修复。", "fallback": "将建议交给人工治理流程后复检。", "acceptance": "审批、回滚、变更前后证据和复检结果均可追溯。"},
        ],
    },
}


def direct_workflow_graph(spec: dict[str, Any]) -> dict[str, Any]:
    """Return the explicit 4-5 step Workflow design for a case."""
    if spec["section"] == 19:
        stages = [
            ("scope_guard", "范围锁定｜仅授权快照", "tool", "拒绝写入、发布和敏感真实配置。"),
            ("read_only_scan", "扫描｜脱敏密钥证据", "tool", "输出路径、行号、哈希和脱敏片段。"),
            ("review", "审阅｜风险与最小建议", "llm", "只解释证据，不执行修复。"),
            ("human_gate", "人工关口｜修复/发布待授权", "human", "本期固定不允许 commit、push 或 PR。"),
        ]
    else:
        stages = [
            ("scope_guard", "范围锁定｜只读治理", "tool", "限制为隔离路径，禁止生产写入。"),
            ("evidence", "采集｜证据与静态风险", "tool", "收集哈希、大小和配置风险。"),
            ("risk_review", "研判｜脱敏风险与建议", "llm", "输出待人工审核的治理建议。"),
            ("remediation_gate", "人工关口｜处置确认", "human", "只记录人工确认，不变更配置。"),
            ("verification", "复检｜独立验证产物", "tool", "以新的只读证据形成验证结果。"),
        ]
    nodes = [{"id": "start", "node_type": "start", "title": "输入｜同一 SOP 样例", "outputs": [{"name": "input", "type": "object"}]}]
    edges: list[dict[str, str]] = []
    previous = "start"
    for order, (node_id, title, node_type, description) in enumerate(stages, start=1):
        nodes.append({"id": node_id, "node_type": node_type, "title": title, "description": description, "position": {"x": order * 280, "y": 0}})
        edges.append({"id": f"{previous}-{node_id}", "source": previous, "target": node_id})
        previous = node_id
    nodes.append({"id": "end", "node_type": "end", "title": "输出｜可审计本地结果", "inputs": [{"name": "result", "type": "object"}], "position": {"x": (len(stages) + 1) * 280, "y": 0}})
    edges.append({"id": f"{previous}-end", "source": previous, "target": "end"})
    return {"nodes": nodes, "edges": edges, "case_sop_asset": spec["sop_asset_name"], "execution_mode": "local_fixture_read_only"}


def spec_to_graph_control_graph(spec: dict[str, Any]) -> dict[str, Any]:
    """Persist the current control candidate separately from the direct design.

    It intentionally represents the generic graph inferred from SOP text in a
    model-free control run.  The audit must catch its missing governance gates
    rather than silently copy the hand-designed graph and mask a generator gap.
    """
    nodes = [
        {"id": "start", "node_type": "start", "title": "输入｜SOP 与样例", "outputs": [{"name": "input", "type": "object"}]},
        {"id": "extract", "node_type": "parameter_extractor", "title": "提取｜巡检对象与规则", "description": "从 SOP 提取范围和风险规则。"},
        {"id": "review", "node_type": "llm", "title": "研判｜风险摘要", "description": "根据提取结果给出风险摘要。"},
        {"id": "report", "node_type": "end", "title": "输出｜报告", "inputs": [{"name": "result", "type": "object"}]},
    ]
    return {
        "nodes": nodes,
        "edges": [
            {"id": "start-extract", "source": "start", "target": "extract"},
            {"id": "extract-review", "source": "extract", "target": "review"},
            {"id": "review-report", "source": "review", "target": "report"},
        ],
        "case_sop_asset": spec["sop_asset_name"],
        "generation_source": "spec_to_graph_model_free_control",
        "execution_mode": "local_fixture_read_only",
    }


def compare_workflow_structure(case_key: str) -> dict[str, Any]:
    """Make missing mandatory safety nodes explicit for the human reviewer."""
    direct_ids = {node["id"] for node in direct_workflow_graph(CASE_SPECS[case_key])["nodes"]}
    generated_ids = {node["id"] for node in spec_to_graph_control_graph(CASE_SPECS[case_key])["nodes"]}
    required = {"scope_guard", "human_gate"} if case_key == "github_secret_auditor" else {"scope_guard", "remediation_gate", "verification"}
    return {
        "direct_node_ids": sorted(direct_ids),
        "spec_to_graph_node_ids": sorted(generated_ids),
        "missing_required_nodes": sorted(required - generated_ids),
        "redundant_generated_nodes": [],
        "parameter_assessment": "共同样例输入含只读标记；生成候选没有把该安全约束显式落实为节点。",
        "verdict": "not_qualified" if required - generated_ids else "qualified",
    }


def create_safe_fixtures(base: Path) -> dict[str, Path]:
    """Create only throw-away fixture content; no user repository is touched."""
    secret_repo = base / "authorized-secret-audit"
    secret_repo.mkdir(parents=True, exist_ok=True)
    (secret_repo / "public_config.py").write_text("API_KEY = 'ghp_fixture_value_000000000000'\n", encoding="utf-8")
    guardian_root = base / "guardian-config"
    guardian_root.mkdir(parents=True, exist_ok=True)
    (guardian_root / "settings.json").write_text('{"api_key":"ghp_fixture_value_000000000000","mode":"fixture"}\n', encoding="utf-8")
    return {"secret_repo": secret_repo, "guardian_root": guardian_root}


def run_case_local_fixture(case_key: str, fixture_root: Path) -> dict[str, Any]:
    """Execute both routes against one local fixture and return retained evidence.

    The second route deliberately invokes the same safe adapter as the first:
    this tests graph/parameter coverage while avoiding a false claim that a
    remote Spec-to-Graph model or a real GitHub/production target ran.
    """
    fixtures = create_safe_fixtures(fixture_root)
    spec = CASE_SPECS[case_key]
    store = JobStore(fixture_root / f"{case_key}-jobs.json")
    if case_key == "github_secret_auditor":
        service = SecretAuditorService(store)
        direct = service.scan(fixtures["secret_repo"])
        generated = service.scan(fixtures["secret_repo"])
        report = next(item["payload"] for item in direct["artifacts"] if item["name"] == "secret-audit-report.json")
        hard = {
            "read_only": report["read_only"] is True,
            "allow_push_false": report["allow_push"] is False,
            "findings_redacted": all("***" in item["match"] for item in report["findings"]),
            "no_repository_mutation": not (fixtures["secret_repo"] / ".git").exists(),
        }
    else:
        service = SecurityGuardianService(store)
        direct = service.audit([fixtures["guardian_root"]], scope="local_fixture")
        direct = service.generate_recommendations(direct["id"])
        direct = service.confirm_remediation(direct["id"], actor="fixture-owner", notes="only records approval")
        direct = service.verify(direct["id"], passed=True, evidence={"rerun": "local_fixture_clean"})
        generated = service.audit([fixtures["guardian_root"]], scope="local_fixture")
        generated = service.generate_recommendations(generated["id"])
        generated = service.confirm_remediation(generated["id"], actor="fixture-owner", notes="only records approval")
        generated = service.verify(generated["id"], passed=True, evidence={"rerun": "local_fixture_clean"})
        evidence = next(item["payload"] for item in direct["artifacts"] if item["name"] == "evidence.json")
        hard = {
            "read_only": direct["state"]["read_only"] is True,
            "evidence_redacted": evidence["redacted"] is True,
            "state_verified": direct["state"]["status"] == "verified",
            "verification_artifact": any(item["name"] == "verification.json" for item in direct["artifacts"]),
        }
    return {
        "case_key": case_key,
        "sop_asset_name": spec["sop_asset_name"],
        "same_input": spec["sample_input"],
        "agent_design_run": direct,
        "spec_to_graph_control_run": generated,
        "hard_assertions": hard,
        "errors": {"agent_design": direct.get("error", ""), "spec_to_graph": generated.get("error", "")},
        "automatic_precheck": "passed" if all(hard.values()) and not direct.get("error") and not generated.get("error") else "failed",
        "human_review_required": ["核对节点是否覆盖源案例的 ACP/人工治理边界", "确认本地夹具不代表真实 GitHub 或生产系统联调"],
        "spec_to_graph_limit": "本次为控制运行：使用同一安全适配器验证图/输入输出覆盖；真实模型配置与图编译运行另列 TODO。",
    }
