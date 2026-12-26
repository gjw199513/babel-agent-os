#!/usr/bin/env python3
"""Seed lightweight, client-facing Structured Services and knowledge libraries.

The data is deliberately synthetic but business-shaped: it makes the local
showcase feel populated without claiming that every record is a production
integration.  Existing assets are never deleted or overwritten.  New records
are idempotent by their client-facing names, and the script writes a database
backup before every apply run.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import sys
import uuid
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
DATABASE_PATH = REPOSITORY_ROOT / "babel-agent-os-api/storage/local/sqlite/babel-agent-os.db"
FILES_ROOT = REPOSITORY_ROOT / "babel-agent-os-api/storage/local/files"
SEED_BATCH = "showcase-inventory-20260811"

DEFAULT_PROCESS_RULE = {
    "pre_process_rules": [
        {"id": "remove_extra_space", "enabled": True},
        {"id": "remove_url_and_email", "enabled": True},
    ],
    "segment": {
        "separators": ["\n\n", "\n", "。|！|？", "；|;\\s", "，|,\\s", " ", ""],
        "chunk_size": 500,
        "chunk_overlap": 50,
    },
}


@dataclass(frozen=True)
class KnowledgeDocument:
    title: str
    scope: str
    focus: str
    keywords: tuple[str, ...]

    @property
    def filename(self) -> str:
        return f"{self.title}.md"

    @property
    def markdown(self) -> str:
        sections = (
            ("适用范围", f"{self.scope}。该资料用于统一团队引用口径，并为工作流、对话服务和人工协同提供基础上下文。"),
            ("关键要点", f"围绕{self.focus}，业务人员需要明确责任角色、输入材料、处理时点和可核验的结果，避免信息只停留在临时沟通中。"),
            ("协同建议", f"涉及跨角色事项时，可由平台记录任务、汇总进展并沉淀结论；稳定的处理经验应持续补充到知识库，供后续检索和复用。"),
        )
        parts = [f"# {self.title}"]
        for heading, content in sections:
            parts.extend((f"## {heading}", content))
        return "\n\n".join(parts) + "\n"


@dataclass(frozen=True)
class KnowledgeSet:
    name: str
    description: str
    documents: tuple[KnowledgeDocument, ...]


KNOWLEDGE_SETS: tuple[KnowledgeSet, ...] = (
    KnowledgeSet(
        "客户运营知识库",
        "沉淀客户分层、服务协同与续约运营资料，支持客户沟通和任务跟进。",
        (
            KnowledgeDocument("客户分层与健康度规范", "适用于客户运营团队进行客户分层、健康度观察和服务计划制定", "合作阶段、业务活跃度和关键风险的统一判断", ("客户运营", "客户分层", "健康度", "服务计划")),
            KnowledgeDocument("客户沟通纪要标准", "适用于客户会议、访谈和项目沟通后的纪要整理", "决策结论、行动项和责任人的完整记录", ("客户沟通", "会议纪要", "行动项", "责任人")),
            KnowledgeDocument("续约机会识别指引", "适用于客户成功团队识别续约窗口和增购机会", "使用情况、价值反馈和关键联系人变化的持续跟踪", ("续约", "客户成功", "增购机会", "价值反馈")),
            KnowledgeDocument("客户诉求升级处理准则", "适用于高优先级客户诉求的分流、升级与闭环", "影响评估、响应时限和跨团队协作边界", ("客户诉求", "问题升级", "服务响应", "协同处理")),
            KnowledgeDocument("重点客户经营行动清单", "适用于重点客户的阶段性经营与服务复盘", "目标对齐、风险事项和下一步行动的统一管理", ("重点客户", "经营复盘", "行动清单", "风险事项")),
            KnowledgeDocument("客户价值回顾月报", "适用于月度客户价值回顾和管理层沟通", "关键成果、待解决问题和资源投入的结构化汇总", ("客户价值", "月报", "管理沟通", "成果汇总")),
        ),
    ),
    KnowledgeSet(
        "项目交付知识库",
        "沉淀项目启动、里程碑、验收和复盘资料，支持跨角色交付协作。",
        (
            KnowledgeDocument("项目启动材料清单", "适用于项目立项和启动阶段的资料准备", "范围说明、角色分工、计划节点和风险初始项的确认", ("项目启动", "范围说明", "角色分工", "里程碑")),
            KnowledgeDocument("里程碑风险检查表", "适用于项目关键节点前的风险核对", "依赖关系、资源状态、交付质量和客户预期的检查", ("里程碑", "项目风险", "交付质量", "依赖关系")),
            KnowledgeDocument("交付变更管理规范", "适用于需求、范围和交付计划发生变化时的处理", "影响评估、责任确认和变更记录的标准化管理", ("交付变更", "影响评估", "变更记录", "项目协同")),
            KnowledgeDocument("项目周例会协同规则", "适用于项目周例会的议题准备和跟进", "进度同步、阻塞事项、风险升级和行动项管理", ("项目周会", "进度同步", "风险升级", "行动项")),
            KnowledgeDocument("验收资料归档说明", "适用于项目交付物和验收材料的统一归档", "验收依据、交付版本和确认记录的完整留存", ("项目验收", "交付资料", "版本管理", "归档")),
            KnowledgeDocument("项目复盘行动建议", "适用于项目阶段结束后的经验沉淀", "有效做法、改进项和后续行动的转化机制", ("项目复盘", "经验沉淀", "改进项", "行动建议")),
        ),
    ),
    KnowledgeSet(
        "风险与合规知识库",
        "沉淀风险识别、合规审阅和业务连续性资料，支持受控研判与处置。",
        (
            KnowledgeDocument("风险事件分级标准", "适用于业务、数据和交付风险的分级判断", "影响范围、紧急程度和处置优先级的一致定义", ("风险事件", "分级标准", "处置优先级", "业务影响")),
            KnowledgeDocument("合同条款审阅要点", "适用于合同和合作条款的初步审阅", "关键义务、责任边界、期限和风险提示的结构化整理", ("合同审阅", "条款风险", "责任边界", "合规")),
            KnowledgeDocument("数据访问权限规范", "适用于数据资产、业务系统和外部工具的访问管理", "授权范围、最小权限和审计留痕的基本要求", ("数据权限", "最小权限", "访问审计", "授权管理")),
            KnowledgeDocument("供应商合规核验清单", "适用于供应商准入和定期复核", "资质材料、服务能力、风险项和复核周期的统一管理", ("供应商", "合规核验", "准入评估", "复核周期")),
            KnowledgeDocument("业务连续性应对指引", "适用于重大事件下的业务保障与恢复", "关键流程、沟通机制、替代方案和恢复验证的协同", ("业务连续性", "应急响应", "恢复验证", "协同机制")),
            KnowledgeDocument("合规审计记录模板", "适用于合规检查和风险处置过程的记录", "检查范围、发现事项、处理意见和跟踪结论的留存", ("合规审计", "风险处置", "记录模板", "跟踪结论")),
        ),
    ),
    KnowledgeSet(
        "产品与市场知识库",
        "沉淀产品定位、市场活动与内容运营资料，支持内容生成和业务协同。",
        (
            KnowledgeDocument("产品价值主张框架", "适用于产品介绍、方案沟通和客户价值表达", "目标客户、核心场景、差异化价值和验证案例的组织方式", ("产品定位", "价值主张", "目标客户", "方案沟通")),
            KnowledgeDocument("市场活动策划清单", "适用于市场活动从策划到复盘的过程管理", "活动目标、触达渠道、内容物料和转化跟踪的协同", ("市场活动", "活动策划", "触达渠道", "转化跟踪")),
            KnowledgeDocument("内容审核口径规范", "适用于对外内容、营销物料和渠道文案的审核", "品牌一致性、事实准确性、表达风险和发布节奏的检查", ("内容审核", "品牌一致性", "发布规范", "风险检查")),
            KnowledgeDocument("渠道投放复盘方法", "适用于渠道投放后的效果分析", "目标达成、成本结构、有效素材和优化方向的统一复盘", ("渠道投放", "效果分析", "内容素材", "运营复盘")),
            KnowledgeDocument("销售话术管理指引", "适用于销售和客户沟通中的标准表达维护", "场景分类、价值表达、异议处理和资料引用的规范", ("销售话术", "客户沟通", "异议处理", "价值表达")),
            KnowledgeDocument("行业竞争信息整理", "适用于行业动态和竞争信息的收集与摘要", "信息来源、判断依据、机会点和风险提示的结构化沉淀", ("行业研究", "竞争信息", "机会识别", "风险提示")),
        ),
    ),
    KnowledgeSet(
        "组织运营知识库",
        "沉淀经营分析、目标协同和内部运营资料，支持管理过程标准化。",
        (
            KnowledgeDocument("月度经营分析口径", "适用于月度经营数据收集和管理分析", "指标范围、统计周期、异常说明和行动建议的统一规则", ("经营分析", "指标口径", "月度复盘", "行动建议")),
            KnowledgeDocument("部门目标协同机制", "适用于跨部门目标拆解与推进", "目标对齐、责任划分、依赖关系和节奏复核的协同方式", ("目标协同", "跨部门", "责任划分", "节奏管理")),
            KnowledgeDocument("会议行动项管理规则", "适用于例会和专题会议中的行动项闭环", "负责人、完成时点、阻塞原因和复核结果的统一记录", ("会议管理", "行动项", "责任人", "闭环")),
            KnowledgeDocument("人才发展沟通指南", "适用于员工发展、能力提升和管理沟通", "发展目标、反馈记录和支持资源的结构化表达", ("人才发展", "管理沟通", "能力提升", "反馈")),
            KnowledgeDocument("采购申请处理规范", "适用于内部采购需求的提交与审核", "申请信息、预算依据、供应商选择和审批记录的管理", ("采购申请", "预算管理", "供应商", "审批")),
            KnowledgeDocument("内部知识维护职责", "适用于内部资料的维护、更新和引用管理", "内容负责人、更新频率、适用范围和反馈机制的明确", ("知识维护", "内容负责人", "更新机制", "内部运营")),
        ),
    ),
)


@dataclass(frozen=True)
class StructuredField:
    key: str
    label: str
    component_type: str
    placeholder: str
    required: bool = False
    options: tuple[str, ...] = ()


@dataclass(frozen=True)
class StructuredServiceSpec:
    name: str
    description: str
    workflow_name: str
    theme: str
    fields: tuple[StructuredField, ...]


STRUCTURED_SERVICES: tuple[StructuredServiceSpec, ...] = (
    StructuredServiceSpec(
        "客户线索评估服务",
        "以结构化字段沉淀客户线索、跟进优先级和建议动作，支持销售协同。",
        "业务表单处理流程",
        "blue",
        (
            StructuredField("customer_name", "客户名称", "text", "请输入客户名称", True),
            StructuredField("industry", "所属行业", "select", "请选择所属行业", True, ("软件服务", "制造业", "教育", "金融", "零售")),
            StructuredField("requirement", "需求概述", "textarea", "请简要描述业务需求", True),
            StructuredField("opportunity_stage", "机会阶段", "select", "请选择当前阶段", True, ("初步接触", "需求确认", "方案沟通", "商务评估")),
            StructuredField("priority", "跟进优先级", "select", "请选择优先级", True, ("高", "中", "常规")),
        ),
    ),
    StructuredServiceSpec(
        "会议纪要行动项服务",
        "将会议议题、决策和后续行动整理为可追踪的结构化记录。",
        "客户会议纪要与任务跟进流程",
        "cyan",
        (
            StructuredField("meeting_topic", "会议主题", "text", "请输入会议主题", True),
            StructuredField("participants", "参会角色", "input-tag", "请输入参会角色", True),
            StructuredField("meeting_notes", "会议要点", "textarea", "请输入讨论要点与决策结论", True),
            StructuredField("action_owner", "行动项负责人", "text", "请输入负责人", True),
            StructuredField("due_date", "目标完成日期", "date", "请选择日期"),
        ),
    ),
    StructuredServiceSpec(
        "经营周报汇总服务",
        "汇总业务进展、经营指标和风险事项，形成管理层可复核的周度摘要。",
        "经营周报生成流程 v1.0",
        "green",
        (
            StructuredField("report_period", "统计周期", "text", "例如：2026 年第 32 周", True),
            StructuredField("business_progress", "业务进展", "textarea", "请输入本周关键进展", True),
            StructuredField("key_metrics", "核心指标", "textarea", "请输入主要指标及变化", True),
            StructuredField("risk_items", "风险事项", "textarea", "请输入需要关注的事项"),
            StructuredField("next_actions", "下周行动", "textarea", "请输入下周重点行动", True),
        ),
    ),
    StructuredServiceSpec(
        "内容审核发布服务",
        "统一记录内容主题、渠道要求和审核意见，辅助内容协作与发布管理。",
        "内容标题策略流程 v1.7",
        "purple",
        (
            StructuredField("content_title", "内容主题", "text", "请输入内容主题", True),
            StructuredField("target_channel", "发布渠道", "multiselect", "请选择发布渠道", True, ("公众号", "企业官网", "行业社区", "销售资料")),
            StructuredField("content_brief", "内容摘要", "textarea", "请输入核心内容与目标", True),
            StructuredField("review_focus", "审核重点", "multiselect", "请选择审核重点", ("品牌表达", "事实准确性", "合规风险", "渠道规范")),
            StructuredField("publish_window", "建议发布时段", "datetime", "请选择建议发布时间"),
        ),
    ),
    StructuredServiceSpec(
        "供应商准入评估服务",
        "以统一字段收集供应商材料、评估结论和后续复核安排。",
        "业务表单处理流程",
        "orange",
        (
            StructuredField("supplier_name", "供应商名称", "text", "请输入供应商名称", True),
            StructuredField("service_category", "服务类别", "select", "请选择服务类别", True, ("技术服务", "咨询服务", "内容服务", "运营服务")),
            StructuredField("qualification_summary", "资质与案例", "textarea", "请输入资质和代表案例", True),
            StructuredField("risk_level", "风险等级", "select", "请选择风险等级", True, ("低", "中", "高")),
            StructuredField("review_recommendation", "准入建议", "select", "请选择准入建议", True, ("建议通过", "补充材料后复核", "暂缓处理")),
        ),
    ),
    StructuredServiceSpec(
        "风险事项研判服务",
        "记录风险影响、处置建议和责任协同信息，支持受控研判与跟踪。",
        "安全巡检与风险研判 · 业务编排方案 v0.9",
        "red",
        (
            StructuredField("risk_title", "风险事项", "text", "请输入风险事项", True),
            StructuredField("impact_scope", "影响范围", "multiselect", "请选择影响范围", True, ("客户服务", "项目交付", "数据资产", "外部连接")),
            StructuredField("risk_description", "情况说明", "textarea", "请输入已知事实和影响", True),
            StructuredField("severity", "紧急程度", "select", "请选择紧急程度", True, ("高", "中", "低")),
            StructuredField("response_owner", "处置负责人", "text", "请输入负责人", True),
        ),
    ),
    StructuredServiceSpec(
        "项目交付验收服务",
        "汇总项目交付物、验收口径和遗留事项，形成可追溯的验收记录。",
        "客户会议纪要与任务跟进流程",
        "arcoblue",
        (
            StructuredField("project_name", "项目名称", "text", "请输入项目名称", True),
            StructuredField("milestone", "验收阶段", "select", "请选择验收阶段", True, ("启动准备", "阶段交付", "最终验收")),
            StructuredField("deliverables", "交付物说明", "textarea", "请输入本次交付物", True),
            StructuredField("acceptance_status", "验收状态", "select", "请选择验收状态", True, ("待确认", "通过", "附条件通过")),
            StructuredField("follow_up", "遗留事项", "textarea", "请输入后续安排"),
        ),
    ),
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="Back up SQLite and add showcase inventory.")
    return parser.parse_args()


def sha3(value: str | bytes) -> str:
    payload = value.encode("utf-8") if isinstance(value, str) else value
    return hashlib.sha3_256(payload).hexdigest()


def json_value(value: object) -> dict:
    if isinstance(value, dict):
        return value
    if isinstance(value, str) and value:
        try:
            parsed = json.loads(value)
        except json.JSONDecodeError:
            return {}
        return parsed if isinstance(parsed, dict) else {}
    return {}


def backup_database(db_path: Path) -> Path:
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup_dir = db_path.parent.parent / "backups" / f"showcase-inventory-{timestamp}"
    backup_dir.mkdir(parents=True, exist_ok=False)
    backup_path = backup_dir / db_path.name
    source = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    destination = sqlite3.connect(backup_path)
    try:
        source.backup(destination)
    finally:
        destination.close()
        source.close()
    return backup_path


def get_account_id(connection: sqlite3.Connection) -> str:
    rows = connection.execute("SELECT id FROM account ORDER BY created_at").fetchall()
    if len(rows) != 1:
        raise RuntimeError("Expected exactly one local showcase account.")
    return str(rows[0][0])


def ensure_dataset(
    connection: sqlite3.Connection, account_id: str, library: KnowledgeSet, now: str
) -> tuple[str, bool]:
    rows = connection.execute(
        "SELECT id FROM dataset WHERE account_id = ? AND name = ?", (account_id, library.name)
    ).fetchall()
    if len(rows) > 1:
        raise RuntimeError(f"Multiple datasets found for {library.name!r}")
    if rows:
        return str(rows[0][0]), False
    dataset_id = str(uuid.uuid4())
    connection.execute(
        "INSERT INTO dataset (id, account_id, name, icon, description, updated_at, created_at, embedding_fingerprint, embedding_reindex_required, index_manifest) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (dataset_id, account_id, library.name, "", library.description, now, now, "", 0, "{}"),
    )
    return dataset_id, True


def ensure_process_rule(
    connection: sqlite3.Connection, account_id: str, dataset_id: str, now: str
) -> tuple[str, bool]:
    row = connection.execute(
        "SELECT id FROM process_rule WHERE dataset_id = ? ORDER BY created_at LIMIT 1", (dataset_id,)
    ).fetchone()
    if row:
        return str(row[0]), False
    process_rule_id = str(uuid.uuid4())
    connection.execute(
        "INSERT INTO process_rule (id, account_id, dataset_id, mode, rule, updated_at, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (process_rule_id, account_id, dataset_id, "automatic", json.dumps(DEFAULT_PROCESS_RULE, ensure_ascii=False), now, now),
    )
    return process_rule_id, True


def next_document_position(connection: sqlite3.Connection, dataset_id: str) -> int:
    return int(connection.execute(
        "SELECT COALESCE(MAX(position), 0) FROM document WHERE dataset_id = ?", (dataset_id,)
    ).fetchone()[0])


def load_keyword_index(connection: sqlite3.Connection, dataset_id: str) -> tuple[str | None, dict[str, set[str]]]:
    row = connection.execute(
        "SELECT id, keyword_table FROM keyword_table WHERE dataset_id = ? ORDER BY created_at LIMIT 1", (dataset_id,)
    ).fetchone()
    if row is None:
        return None, {}
    raw = json_value(row[1])
    return str(row[0]), {str(key): set(value) for key, value in raw.items() if isinstance(value, list)}


def write_markdown_document(
    connection: sqlite3.Connection,
    account_id: str,
    dataset_id: str,
    process_rule_id: str,
    document: KnowledgeDocument,
    position: int,
    now: str,
    keyword_index: dict[str, set[str]],
    created_files: list[Path],
) -> int:
    document_id = str(uuid.uuid4())
    upload_file_id = str(uuid.uuid4())
    file_key = f"accounts/{account_id}/showcase/knowledge/2026/08/11/{document_id}.md"
    file_path = FILES_ROOT / file_key
    markdown = document.markdown
    file_path.parent.mkdir(parents=True, exist_ok=True)
    file_path.write_text(markdown, encoding="utf-8")
    created_files.append(file_path)
    sections = (
        ("适用范围", f"{document.title}｜适用范围\n{document.scope}。该资料用于统一团队引用口径，并为工作流、对话服务和人工协同提供基础上下文。"),
        ("关键要点", f"{document.title}｜关键要点\n围绕{document.focus}，业务人员需要明确责任角色、输入材料、处理时点和可核验的结果，避免信息只停留在临时沟通中。"),
        ("协同建议", f"{document.title}｜协同建议\n涉及跨角色事项时，可由平台记录任务、汇总进展并沉淀结论；稳定的处理经验应持续补充到知识库，供后续检索和复用。"),
    )
    character_count = sum(len(content) for _heading, content in sections)
    connection.execute(
        "INSERT INTO upload_file (id, account_id, name, key, size, extension, mime_type, hash, updated_at, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (upload_file_id, account_id, document.filename, file_key, len(markdown.encode("utf-8")), "md", "text/markdown", sha3(markdown), now, now),
    )
    connection.execute(
        "INSERT INTO document (id, account_id, dataset_id, upload_file_id, process_rule_id, batch, name, position, character_count, token_count, processing_started_at, parsing_completed_at, splitting_completed_at, indexing_completed_at, completed_at, error, enabled, status, updated_at, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (document_id, account_id, dataset_id, upload_file_id, process_rule_id, SEED_BATCH, document.filename, position, character_count, character_count, now, now, now, now, now, "", 1, "completed", now, now),
    )
    for segment_position, (_heading, content) in enumerate(sections, start=1):
        segment_id = str(uuid.uuid4())
        keywords = list(document.keywords)
        connection.execute(
            "INSERT INTO segment (id, account_id, dataset_id, document_id, node_id, position, content, character_count, token_count, keywords, hash, hit_count, enabled, processing_started_at, indexing_completed_at, completed_at, error, status, updated_at, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (segment_id, account_id, dataset_id, document_id, str(uuid.uuid4()), segment_position, content, len(content), len(content), json.dumps(keywords, ensure_ascii=False), sha3(content), 0, 1, now, now, now, "", "completed", now, now),
        )
        for keyword in keywords:
            keyword_index.setdefault(keyword, set()).add(segment_id)
    return len(sections)


def ensure_library_documents(
    connection: sqlite3.Connection, account_id: str, library: KnowledgeSet, now: str, created_files: list[Path]
) -> tuple[int, int, int]:
    dataset_id, dataset_created = ensure_dataset(connection, account_id, library, now)
    process_rule_id, rule_created = ensure_process_rule(connection, account_id, dataset_id, now)
    existing = {
        str(row[0]) for row in connection.execute("SELECT name FROM document WHERE dataset_id = ?", (dataset_id,))
    }
    position = next_document_position(connection, dataset_id)
    keyword_table_id, keyword_index = load_keyword_index(connection, dataset_id)
    documents_added = 0
    segments_added = 0
    for document in library.documents:
        if document.filename in existing:
            continue
        position += 1
        segments_added += write_markdown_document(
            connection, account_id, dataset_id, process_rule_id, document, position, now, keyword_index, created_files
        )
        documents_added += 1
    if keyword_table_id is None:
        connection.execute(
            "INSERT INTO keyword_table (id, dataset_id, keyword_table, updated_at, created_at) VALUES (?, ?, ?, ?, ?)",
            (str(uuid.uuid4()), dataset_id, json.dumps({key: sorted(value) for key, value in keyword_index.items()}, ensure_ascii=False), now, now),
        )
    elif documents_added:
        connection.execute(
            "UPDATE keyword_table SET keyword_table = ?, updated_at = ? WHERE id = ?",
            (json.dumps({key: sorted(value) for key, value in keyword_index.items()}, ensure_ascii=False), now, keyword_table_id),
        )
    return int(dataset_created), documents_added, segments_added + int(rule_created) * 0


def input_config(field: StructuredField) -> dict:
    is_multiple = field.component_type in {"multiselect", "input-tag"}
    config = {
        "allowClear": True,
        "componentType": field.component_type,
        "fileTypes": "",
        "label": field.label,
        "maxRows": 6,
        "minRows": 3,
        "multiple": is_multiple,
        "options": list(field.options),
        "placeholder": field.placeholder,
        "precision": 2,
        "required": field.required,
        "validationMessage": "",
        "validationPattern": "",
        "validationType": "none",
        "values": [],
        "width": 24,
    }
    if field.component_type in {"multiselect", "input-tag"}:
        config["inputType"] = "string"
    if field.component_type in {"date", "datetime"}:
        config["dateFormat"] = "YYYY-MM-DD HH:mm:ss" if field.component_type == "datetime" else "YYYY-MM-DD"
    return config


def structured_service_config(spec: StructuredServiceSpec) -> dict:
    inputs = {field.key: input_config(field) for field in spec.fields}
    return {
        "form": {"template": "standard", "theme": spec.theme, "layout": "single", "fields": []},
        "inputs": inputs,
        "outputs": {
            "summary": {"label": "处理摘要", "componentType": "text", "displayFormat": "markdown", "auto_copy": True, "syntax_highlight": False},
            "next_action": {"label": "后续建议", "componentType": "text", "displayFormat": "text", "auto_copy": True, "syntax_highlight": False},
        },
        "display_config": {
            "name": spec.name,
            "description": spec.description,
            "background": {"type": "aurora-background", "config": {"gridColor": "#d7e5ff", "squareColor": "#165dff", "opacity": 0.12, "width": 36, "height": 36, "horizontalSquares": 24, "verticalSquares": 24}},
            "text_effects": [],
            "avatar": "",
            "settings": {"collect_statistics": True, "max_execution_time": 300, "require_login": False},
        },
        "settings": {"require_login": False, "collect_statistics": True, "max_execution_time": 300},
    }


def field_value(field: StructuredField, index: int) -> object:
    if field.component_type == "multiselect":
        return list(field.options[:2])
    if field.component_type == "input-tag":
        return [f"{field.label}协同角色", "业务负责人"]
    if field.component_type == "select":
        return field.options[index % len(field.options)] if field.options else "已确认"
    if field.component_type == "date":
        return f"2026-08-{8 + index:02d}"
    if field.component_type == "datetime":
        return f"2026-08-{8 + index:02d} 10:30:00"
    if field.component_type == "textarea":
        return f"围绕{field.label}完成信息汇总，已形成可供后续协同和复核的业务说明。"
    return f"{field.label}示例信息 {index + 1}"


def ensure_structured_service(
    connection: sqlite3.Connection, account_id: str, spec: StructuredServiceSpec, now: str
) -> tuple[str, bool, int]:
    row = connection.execute(
        "SELECT id FROM structured_service WHERE account_id = ? AND name = ?", (account_id, spec.name)
    ).fetchone()
    if row:
        service_id = str(row[0])
        created = False
    else:
        workflow = connection.execute(
            "SELECT id FROM workflow WHERE name = ? AND status = 'published' ORDER BY updated_at DESC LIMIT 1",
            (spec.workflow_name,),
        ).fetchone()
        if workflow is None:
            raise RuntimeError(f"Expected published workflow not found: {spec.workflow_name}")
        service_id = str(uuid.uuid4())
        config = structured_service_config(spec)
        serialized = json.dumps(config, ensure_ascii=False)
        connection.execute(
            "INSERT INTO structured_service (id, account_id, name, description, icon, workflow_id, config, draft_config, status, published_at, updated_at, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (service_id, account_id, spec.name, spec.description, "", str(workflow[0]), serialized, serialized, "published", now, now, now),
        )
        created = True

    existing_executions = int(connection.execute(
        "SELECT COUNT(*) FROM structured_service_execution WHERE structured_service_id = ?", (service_id,)
    ).fetchone()[0])
    executions_added = 0
    for index in range(existing_executions, 2):
        input_data = {field.key: field_value(field, index) for field in spec.fields}
        output_data = {
            "summary": f"{spec.name}已完成第 {index + 1} 次业务记录整理，关键字段已归纳并可供后续协同引用。",
            "next_action": "建议由责任角色确认结论并跟进下一步安排。",
            "status": "已形成处理建议",
        }
        connection.execute(
            "INSERT INTO structured_service_execution (id, structured_service_id, account_id, user_ip, input_data, output_data, status, execution_time, updated_at, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (str(uuid.uuid4()), service_id, account_id, "127.0.0.1", json.dumps(input_data, ensure_ascii=False), json.dumps(output_data, ensure_ascii=False), "completed", round(0.82 + index * 0.17, 2), now, now),
        )
        executions_added += 1
    return service_id, created, executions_added


def patch_existing_structured_display_metadata(connection: sqlite3.Connection, now: str) -> int:
    targets = {
        "简历内容优化服务": "把现有简历优化为结构清晰、表达专业的业务材料。",
        "业务表单处理服务": "以结构化字段配置承接业务数据提交、处理和结果返回。",
    }
    updated = 0
    for name, description in targets.items():
        row = connection.execute(
            "SELECT id, config, draft_config FROM structured_service WHERE name = ?", (name,)
        ).fetchone()
        if row is None:
            continue
        payloads: list[str] = []
        changed = False
        for raw in (row[1], row[2]):
            config = json_value(raw)
            display = config.setdefault("display_config", {})
            if display.get("name") != name:
                display["name"] = name
                changed = True
            if display.get("description") != description:
                display["description"] = description
                changed = True
            payloads.append(json.dumps(config, ensure_ascii=False))
        if changed:
            connection.execute(
                "UPDATE structured_service SET config = ?, draft_config = ?, updated_at = ? WHERE id = ?",
                (payloads[0], payloads[1], now, row[0]),
            )
            updated += 1
    return updated


def plan_summary(connection: sqlite3.Connection) -> tuple[int, int, int, int]:
    account_id = get_account_id(connection)
    datasets = 0
    documents = 0
    for library in KNOWLEDGE_SETS:
        row = connection.execute(
            "SELECT id FROM dataset WHERE account_id = ? AND name = ?", (account_id, library.name)
        ).fetchone()
        if row is None:
            datasets += 1
            documents += len(library.documents)
            continue
        existing = {str(item[0]) for item in connection.execute("SELECT name FROM document WHERE dataset_id = ?", (row[0],))}
        documents += sum(document.filename not in existing for document in library.documents)
    services = 0
    executions = 0
    for spec in STRUCTURED_SERVICES:
        row = connection.execute(
            "SELECT id FROM structured_service WHERE account_id = ? AND name = ?", (account_id, spec.name)
        ).fetchone()
        if row is None:
            services += 1
            executions += 2
        else:
            count = int(connection.execute(
                "SELECT COUNT(*) FROM structured_service_execution WHERE structured_service_id = ?", (row[0],)
            ).fetchone()[0])
            executions += max(0, 2 - count)
    return datasets, documents, services, executions


def validate_showcase_inventory(connection: sqlite3.Connection, account_id: str) -> None:
    dataset_count = int(connection.execute("SELECT COUNT(*) FROM dataset WHERE account_id = ?", (account_id,)).fetchone()[0])
    if dataset_count < 7:
        raise RuntimeError(f"Expected at least 7 knowledge libraries, found {dataset_count}")
    for library in KNOWLEDGE_SETS:
        count = int(connection.execute(
            "SELECT COUNT(*) FROM document AS doc JOIN dataset AS data ON data.id = doc.dataset_id WHERE data.account_id = ? AND data.name = ?",
            (account_id, library.name),
        ).fetchone()[0])
        if count < 6:
            raise RuntimeError(f"Knowledge library {library.name!r} has only {count} documents")
    placeholders = ", ".join("?" for _spec in STRUCTURED_SERVICES)
    published = int(connection.execute(
        f"SELECT COUNT(*) FROM structured_service WHERE account_id = ? AND name IN ({placeholders}) AND status = 'published'",
        (account_id, *(spec.name for spec in STRUCTURED_SERVICES)),
    ).fetchone()[0])
    if published < len(STRUCTURED_SERVICES):
        raise RuntimeError(f"Expected {len(STRUCTURED_SERVICES)} published showcase structured services, found {published}")
    for spec in STRUCTURED_SERVICES:
        count = int(connection.execute(
            "SELECT COUNT(*) FROM structured_service_execution AS execution JOIN structured_service AS service ON service.id = execution.structured_service_id WHERE service.account_id = ? AND service.name = ? AND execution.status = 'completed'",
            (account_id, spec.name),
        ).fetchone()[0])
        if count < 2:
            raise RuntimeError(f"Structured service {spec.name!r} has only {count} completed showcase records")


def main() -> int:
    args = parse_args()
    if not DATABASE_PATH.is_file():
        print(f"Database not found: {DATABASE_PATH}", file=sys.stderr)
        return 2

    read_connection = sqlite3.connect(f"file:{DATABASE_PATH}?mode=ro", uri=True)
    try:
        datasets, documents, services, executions = plan_summary(read_connection)
    finally:
        read_connection.close()
    print(
        "Planned showcase inventory: "
        f"{datasets} knowledge libraries, {documents} Markdown documents, "
        f"{services} structured services and {executions} completed service records."
    )
    if not args.apply:
        print("Dry run only. Re-run with --apply to create a backup and insert the records.")
        return 0

    backup_path = backup_database(DATABASE_PATH)
    connection = sqlite3.connect(DATABASE_PATH, timeout=10)
    created_files: list[Path] = []
    try:
        connection.execute("BEGIN IMMEDIATE")
        now = datetime.now().replace(microsecond=0).isoformat(sep=" ")
        account_id = get_account_id(connection)
        datasets_created = documents_created = segments_created = 0
        for library in KNOWLEDGE_SETS:
            created, documents, segments = ensure_library_documents(connection, account_id, library, now, created_files)
            datasets_created += created
            documents_created += documents
            segments_created += segments
        services_created = executions_created = 0
        for spec in STRUCTURED_SERVICES:
            _service_id, created, executions = ensure_structured_service(connection, account_id, spec, now)
            services_created += int(created)
            executions_created += executions
        display_metadata_updated = patch_existing_structured_display_metadata(connection, now)
        validate_showcase_inventory(connection, account_id)
        integrity = [row[0] for row in connection.execute("PRAGMA integrity_check")]
        if integrity != ["ok"]:
            raise RuntimeError(f"SQLite integrity check failed: {integrity}")
        foreign_key_issues = list(connection.execute("PRAGMA foreign_key_check"))
        if foreign_key_issues:
            raise RuntimeError(f"Foreign-key check found issues: {foreign_key_issues}")
        connection.commit()
        print(
            "Committed showcase inventory: "
            f"{datasets_created} libraries, {documents_created} documents, {segments_created} segments, "
            f"{services_created} structured services, {executions_created} completed service records, "
            f"{display_metadata_updated} existing display-metadata updates."
        )
        print(f"Backup: {backup_path}")
        print("Validation: at least 7 libraries; 6 documents per new library; 7 published structured services; integrity_check=ok; foreign_key_check=ok")
        return 0
    except Exception:
        if connection.in_transaction:
            connection.rollback()
        for path in created_files:
            path.unlink(missing_ok=True)
        raise
    finally:
        connection.close()


if __name__ == "__main__":
    raise SystemExit(main())
