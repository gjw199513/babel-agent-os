#!/usr/bin/env python3
"""Add polished, client-facing knowledge documents to the local showcase DB.

The seed is intentionally idempotent and runs only with --apply.  It creates
real Markdown source files under the local storage root, then adds matching
upload-file, document, segment, processing-rule and keyword-index records.
It does not start the backend or change the vector store while services are
stopped.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import sys
import uuid
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
DATABASE_PATH = (
    REPOSITORY_ROOT
    / "babel-agent-os-api/storage/local/sqlite/babel-agent-os.db"
)
FILES_ROOT = REPOSITORY_ROOT / "babel-agent-os-api/storage/local/files"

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
    sections: tuple[tuple[str, str], ...]
    keywords: tuple[str, ...]

    @property
    def filename(self) -> str:
        return f"{self.title}.md"

    @property
    def markdown(self) -> str:
        parts = [f"# {self.title}"]
        for heading, content in self.sections:
            parts.extend((f"## {heading}", content))
        return "\n\n".join(parts) + "\n"


KNOWLEDGE_SETS: dict[str, tuple[KnowledgeDocument, ...]] = {
    "业务知识文档": (
        KnowledgeDocument(
            "客户运营服务手册",
            (
                ("适用范围", "本手册用于客户运营、客户成功与交付协同场景。团队以客户目标为中心，统一维护客户档案、关键联系人、服务事项与阶段成果，确保每次沟通均有可追溯的业务记录。"),
                ("客户分层", "客户按照合作阶段、业务规模、续约机会和服务复杂度进行分层。重点客户由客户成功经理牵头建立服务计划，常规客户采用标准节奏完成回访、资料推送与需求收集。"),
                ("服务闭环", "服务事项应记录负责人、完成时点、交付物与下一步动作。对于跨部门问题，运营人员负责发起协同并在统一看板中更新状态，直至客户确认结果或形成明确的后续安排。"),
            ),
            ("客户运营", "客户分层", "服务计划", "协同看板", "交付物"),
        ),
        KnowledgeDocument(
            "项目交付协作说明",
            (
                ("交付原则", "项目交付以目标清晰、责任明确、过程透明为基本原则。启动阶段确认范围、里程碑、风险项和沟通机制，执行阶段以任务看板同步进度和依赖关系。"),
                ("关键角色", "项目负责人统筹计划和资源，业务负责人确认需求与验收口径，实施成员完成配置、开发与资料准备。涉及多个专业领域时，可由智能体协助整理信息、生成纪要和跟踪待办。"),
                ("质量控制", "每个里程碑需沉淀可核验的输出，包括方案、配置说明、数据记录或交付文档。变更事项应说明影响范围、处理优先级和目标完成时间，并通过项目看板持续跟踪。"),
            ),
            ("项目交付", "里程碑", "项目看板", "任务协同", "质量控制"),
        ),
        KnowledgeDocument(
            "智能客服知识维护规范",
            (
                ("知识来源", "客服知识应来自已确认的产品说明、服务政策、常见问题和有效案例。内容负责人需标注适用范围、生效时间与维护人，避免将临时口径写入长期知识库。"),
                ("更新流程", "业务发生变化时，维护人先提交变更说明，再由相关负责人核对。更新后的内容按照主题、产品、流程和角色设置标签，并保留来源信息，方便后续检索与追溯。"),
                ("反馈改进", "客服对话中的高频问题、无法命中的问题和用户反馈应定期汇总。团队根据问题优先级补充知识条目，必要时同步优化提示词、工具调用和人工转接策略。"),
            ),
            ("智能客服", "知识维护", "常见问题", "人工转接", "提示词"),
        ),
        KnowledgeDocument(
            "产品功能发布管理指引",
            (
                ("发布准备", "功能进入发布计划前，应完成需求说明、范围确认、影响评估和用户沟通材料。涉及权限、数据结构或外部接口的变更，需要在发布说明中明确兼容性与回退安排。"),
                ("协同机制", "产品、研发、交付和运营在发布窗口前同步任务清单。平台可通过工作流编排发布检查项、通知节点和人工确认节点，将跨角色协同过程沉淀为可复用流程。"),
                ("发布后跟踪", "发布完成后关注关键功能使用情况、异常反馈和用户咨询。负责人汇总结果并形成简短复盘，识别可以纳入知识库、Skill 或自动化工作流的改进点。"),
            ),
            ("产品发布", "变更管理", "权限配置", "工作流", "复盘"),
        ),
        KnowledgeDocument(
            "风险事件分级与响应规则",
            (
                ("分级原则", "风险事件按影响范围、紧急程度、业务损失和处置复杂度进行分级。高优先级事件优先保障业务连续性，并由明确的牵头角色协调技术、业务和客户沟通。"),
                ("响应流程", "事件发生后先记录事实、影响对象和当前状态，再安排责任人处理。需要跨团队协作时，可将分析、方案制定、沟通记录和行动项分配给不同智能体或人工角色。"),
                ("复盘沉淀", "事件关闭后整理处置时间线、关键决策、有效措施和待改进事项。复盘结论进入知识库，供后续风险识别、工作流优化和团队培训使用。"),
            ),
            ("风险事件", "分级响应", "业务连续性", "跨团队协作", "复盘"),
        ),
        KnowledgeDocument(
            "数据资产字段口径说明",
            (
                ("字段管理", "数据资产按业务主题建立字段目录，字段应包含名称、类型、来源、维护人、更新频率和使用说明。关键字段需要明确唯一性、必填规则和展示格式。"),
                ("口径统一", "涉及指标计算时，应统一统计周期、过滤条件、去重规则和异常处理方式。任何口径调整均需记录生效时间与影响范围，保证报表、对话服务和工作流引用同一套定义。"),
                ("质量检查", "数据质量关注完整性、准确性、及时性和一致性。平台可将字段校验、异常识别、人工确认和结果回写编排为工作流，并保留处理过程供业务复核。"),
            ),
            ("数据资产", "字段口径", "指标计算", "数据质量", "人工确认"),
        ),
    ),
    "业务流程资料库": (
        KnowledgeDocument(
            "销售线索处理流程",
            (
                ("线索接入", "销售线索进入平台后，先记录来源、联系人、所属行业、需求描述和预计合作时间。系统根据预设规则补齐基础信息，并将线索分配给对应的销售或客户成功角色。"),
                ("评估与跟进", "负责人从需求匹配度、预算、决策链路和合作紧迫度等维度评估线索质量。高价值线索进入重点跟进清单，普通线索按照培育节奏发送资料、安排沟通并持续更新进展。"),
                ("结果沉淀", "每次跟进后需更新沟通摘要、风险点、下一步动作和预计完成时间。有效案例可沉淀为解决方案资产，帮助后续线索评估和销售协同。"),
            ),
            ("销售线索", "线索评估", "客户跟进", "销售协同", "解决方案"),
        ),
        KnowledgeDocument(
            "会议纪要与行动项闭环",
            (
                ("会前准备", "会议组织者在会前明确议题、参与角色、所需资料和预期结论。重要会议可提前由智能体汇总历史沟通、相关数据和待决事项，帮助参会人员快速进入主题。"),
                ("纪要生成", "会议结束后，将讨论要点、决策结论、风险事项和行动项整理为结构化纪要。每项行动需包含负责人、协作人、目标时间和完成标准，避免仅记录模糊的待办描述。"),
                ("执行跟踪", "行动项进入任务看板后，负责人持续更新进度与阻塞因素。对于逾期或跨团队事项，平台可触发提醒、汇总风险并在下一次例会前生成跟进清单。"),
            ),
            ("会议纪要", "行动项", "任务看板", "风险跟进", "协作提醒"),
        ),
        KnowledgeDocument(
            "供应商准入评估流程",
            (
                ("资料收集", "供应商提交基本信息、服务能力、交付案例、合规材料和报价说明。采购或业务人员检查资料完整性，并对缺失项发起补充请求。"),
                ("综合评估", "评估从业务匹配、交付能力、服务质量、合规风险和成本结构等维度展开。不同角色可并行完成专业判断，再由主管角色汇总意见并形成准入建议。"),
                ("结果管理", "准入结论分为通过、附条件通过和暂缓处理。结果需记录依据、有效期、复核节点和后续要求，并进入供应商档案供项目和采购团队查询。"),
            ),
            ("供应商", "准入评估", "合规材料", "采购协同", "风险管理"),
        ),
        KnowledgeDocument(
            "客户工单分流与升级规范",
            (
                ("工单识别", "客户工单进入后，系统识别问题主题、产品范围、紧急程度、客户影响和所需资料。信息不足的工单先由客服补充关键上下文，再进入正式分流流程。"),
                ("处理分流", "标准咨询由知识库和客服服务优先处理；需要专业判断的问题分配给对应产品、交付或技术角色；高优先级问题自动通知责任人并建立升级记录。"),
                ("升级与关闭", "升级工单需明确当前影响、已采取动作、期望支持和响应时限。问题解决后由负责人填写处理说明，并将可复用的结论回写到知识库与标准答复中。"),
            ),
            ("客户工单", "智能分流", "问题升级", "知识库", "标准答复"),
        ),
        KnowledgeDocument(
            "内容审核与发布流程",
            (
                ("内容准备", "内容团队提交标题、正文、素材、目标渠道和发布时间建议。系统检查基础字段、链接、素材格式和敏感表达，并将需要人工判断的事项标记出来。"),
                ("审核协作", "审核角色从品牌一致性、业务准确性、合规要求和渠道规范等角度提出意见。多角色意见通过统一任务流汇总，减少反复沟通和版本遗漏。"),
                ("发布与复盘", "审核通过后按渠道生成发布包，记录版本、素材和发布时间。发布后汇总互动、咨询和转化反馈，将高质量内容主题沉淀为后续运营素材。"),
            ),
            ("内容审核", "多渠道发布", "合规要求", "版本管理", "运营复盘"),
        ),
        KnowledgeDocument(
            "月度经营分析流程",
            (
                ("数据准备", "月度分析开始前统一收集业务指标、客户进展、项目交付、风险事项和资源投入。各部门按照统一字段口径提交数据，避免因统计范围不同造成结论偏差。"),
                ("分析协同", "分析过程关注目标完成度、变化趋势、关键驱动因素和异常项。平台可并行分配数据整理、趋势解读、风险识别和行动建议等任务，再由主管角色汇总经营结论。"),
                ("行动落地", "分析结论应形成明确的行动清单，包含优先级、负责人、完成时间和衡量方式。行动项同步到项目或任务看板，并在下一周期对完成情况和实际效果进行复核。"),
            ),
            ("经营分析", "业务指标", "趋势解读", "行动清单", "管理复核"),
        ),
    ),
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Create a database backup and insert the showcase knowledge documents.",
    )
    return parser.parse_args()


def backup_database(db_path: Path) -> Path:
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup_dir = db_path.parent.parent / "backups" / f"knowledge-enrichment-{timestamp}"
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


def sha3(value: str | bytes) -> str:
    content = value.encode("utf-8") if isinstance(value, str) else value
    return hashlib.sha3_256(content).hexdigest()


def get_account_id(connection: sqlite3.Connection) -> str:
    rows = connection.execute("SELECT id FROM account ORDER BY created_at LIMIT 2").fetchall()
    if len(rows) != 1:
        raise RuntimeError("The local presentation database must contain exactly one account.")
    return str(rows[0][0])


def get_dataset_ids(connection: sqlite3.Connection) -> dict[str, str]:
    result: dict[str, str] = {}
    for name in KNOWLEDGE_SETS:
        rows = connection.execute("SELECT id FROM dataset WHERE name = ?", (name,)).fetchall()
        if len(rows) != 1:
            raise RuntimeError(f"Expected exactly one dataset named {name!r}.")
        result[name] = str(rows[0][0])
    return result


def ensure_process_rule(
    connection: sqlite3.Connection, account_id: str, dataset_id: str, now: str
) -> tuple[str, bool]:
    row = connection.execute(
        "SELECT id FROM process_rule WHERE dataset_id = ? ORDER BY created_at LIMIT 1",
        (dataset_id,),
    ).fetchone()
    if row:
        return str(row[0]), False
    process_rule_id = str(uuid.uuid4())
    connection.execute(
        "INSERT INTO process_rule (id, account_id, dataset_id, mode, rule, updated_at, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (
            process_rule_id,
            account_id,
            dataset_id,
            "automatic",
            json.dumps(DEFAULT_PROCESS_RULE, ensure_ascii=False),
            now,
            now,
        ),
    )
    return process_rule_id, True


def next_document_position(connection: sqlite3.Connection, dataset_id: str) -> int:
    return int(
        connection.execute(
            "SELECT COALESCE(MAX(position), 0) FROM document WHERE dataset_id = ?",
            (dataset_id,),
        ).fetchone()[0]
    )


def existing_document_names(connection: sqlite3.Connection, dataset_id: str) -> set[str]:
    return {
        str(row[0])
        for row in connection.execute(
            "SELECT name FROM document WHERE dataset_id = ?", (dataset_id,)
        )
    }


def load_keyword_table(connection: sqlite3.Connection, dataset_id: str) -> tuple[str | None, dict[str, set[str]]]:
    row = connection.execute(
        "SELECT id, keyword_table FROM keyword_table WHERE dataset_id = ? ORDER BY created_at LIMIT 1",
        (dataset_id,),
    ).fetchone()
    if row is None:
        return None, {}
    try:
        raw = json.loads(row[1]) if row[1] else {}
    except json.JSONDecodeError:
        raw = {}
    return str(row[0]), {key: set(value) for key, value in raw.items()}


def write_document_file(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def seed(connection: sqlite3.Connection, created_files: list[Path]) -> tuple[int, int, int]:
    now = datetime.now().replace(microsecond=0).isoformat(sep=" ")
    account_id = get_account_id(connection)
    dataset_ids = get_dataset_ids(connection)
    created_documents = 0
    created_segments = 0
    created_process_rules = 0

    for dataset_name, documents in KNOWLEDGE_SETS.items():
        dataset_id = dataset_ids[dataset_name]
        process_rule_id, process_rule_created = ensure_process_rule(
            connection, account_id, dataset_id, now
        )
        if process_rule_created:
            created_process_rules += 1

        position = next_document_position(connection, dataset_id)
        known_names = existing_document_names(connection, dataset_id)
        keyword_table_id, keyword_index = load_keyword_table(connection, dataset_id)

        documents_added_for_dataset = 0
        for document in documents:
            if document.filename in known_names:
                continue

            document_id = str(uuid.uuid4())
            upload_file_id = str(uuid.uuid4())
            file_key = f"accounts/{account_id}/uploads/2026/08/11/{document_id}.md"
            file_path = FILES_ROOT / file_key
            markdown = document.markdown
            write_document_file(file_path, markdown)
            created_files.append(file_path)
            position += 1

            connection.execute(
                "INSERT INTO upload_file (id, account_id, name, key, size, extension, mime_type, hash, updated_at, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    upload_file_id,
                    account_id,
                    document.filename,
                    file_key,
                    len(markdown.encode("utf-8")),
                    "md",
                    "text/markdown",
                    sha3(markdown),
                    now,
                    now,
                ),
            )

            segments: list[tuple[str, str]] = [
                (heading, f"{document.title}｜{heading}\n{content}")
                for heading, content in document.sections
            ]
            total_characters = sum(len(content) for _heading, content in segments)
            total_tokens = sum(len(content) for _heading, content in segments)
            connection.execute(
                "INSERT INTO document (id, account_id, dataset_id, upload_file_id, process_rule_id, batch, name, position, character_count, token_count, processing_started_at, parsing_completed_at, splitting_completed_at, indexing_completed_at, completed_at, error, enabled, status, updated_at, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    document_id,
                    account_id,
                    dataset_id,
                    upload_file_id,
                    process_rule_id,
                    "client-showcase-knowledge-20260811",
                    document.filename,
                    position,
                    total_characters,
                    total_tokens,
                    now,
                    now,
                    now,
                    now,
                    now,
                    "",
                    1,
                    "completed",
                    now,
                    now,
                ),
            )

            for segment_position, (_heading, content) in enumerate(segments, start=1):
                segment_id = str(uuid.uuid4())
                node_id = str(uuid.uuid4())
                segment_keywords = list(dict.fromkeys(document.keywords))
                connection.execute(
                    "INSERT INTO segment (id, account_id, dataset_id, document_id, node_id, position, content, character_count, token_count, keywords, hash, hit_count, enabled, processing_started_at, indexing_completed_at, completed_at, error, status, updated_at, created_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        segment_id,
                        account_id,
                        dataset_id,
                        document_id,
                        node_id,
                        segment_position,
                        content,
                        len(content),
                        len(content),
                        json.dumps(segment_keywords, ensure_ascii=False),
                        sha3(content),
                        0,
                        1,
                        now,
                        now,
                        now,
                        "",
                        "completed",
                        now,
                        now,
                    ),
                )
                for keyword in segment_keywords:
                    keyword_index.setdefault(keyword, set()).add(segment_id)
                created_segments += 1

            created_documents += 1
            documents_added_for_dataset += 1

        if keyword_table_id is None:
            keyword_table_id = str(uuid.uuid4())
            connection.execute(
                "INSERT INTO keyword_table (id, dataset_id, keyword_table, updated_at, created_at) VALUES (?, ?, ?, ?, ?)",
                (
                    keyword_table_id,
                    dataset_id,
                    json.dumps({key: sorted(value) for key, value in keyword_index.items()}, ensure_ascii=False),
                    now,
                    now,
                ),
            )
        elif documents_added_for_dataset:
            connection.execute(
                "UPDATE keyword_table SET keyword_table = ?, updated_at = ? WHERE id = ?",
                (
                    json.dumps({key: sorted(value) for key, value in keyword_index.items()}, ensure_ascii=False),
                    now,
                    keyword_table_id,
                ),
            )

    return created_documents, created_segments, created_process_rules


def main() -> int:
    args = parse_args()
    if not DATABASE_PATH.is_file():
        print(f"Database not found: {DATABASE_PATH}", file=sys.stderr)
        return 2

    if not args.apply:
        document_count = sum(len(documents) for documents in KNOWLEDGE_SETS.values())
        print(
            f"Planned knowledge enrichment: {document_count} Markdown documents and "
            f"{document_count * 3} completed segments across {len(KNOWLEDGE_SETS)} datasets."
        )
        print("Dry run only. Re-run with --apply to create a backup and insert the records.")
        return 0

    backup_path = backup_database(DATABASE_PATH)
    connection = sqlite3.connect(DATABASE_PATH, timeout=5)
    created_files: list[Path] = []
    try:
        connection.execute("BEGIN IMMEDIATE")
        documents, segments, process_rules = seed(connection, created_files)
        integrity = [row[0] for row in connection.execute("PRAGMA integrity_check")]
        if integrity != ["ok"]:
            raise RuntimeError(f"SQLite integrity check failed: {integrity}")
        foreign_key_issues = list(connection.execute("PRAGMA foreign_key_check"))
        if foreign_key_issues:
            raise RuntimeError(f"Foreign-key check found issues: {foreign_key_issues}")
        connection.commit()
        print(
            f"Inserted {documents} documents, {segments} segments and {process_rules} processing rules."
        )
        print(f"Backup: {backup_path}")
        print("Validation: integrity_check=ok; foreign_key_check=ok")
        return 0
    except Exception:
        if connection.in_transaction:
            connection.rollback()
        for created_file in created_files:
            created_file.unlink(missing_ok=True)
        raise
    finally:
        connection.close()


if __name__ == "__main__":
    raise SystemExit(main())
