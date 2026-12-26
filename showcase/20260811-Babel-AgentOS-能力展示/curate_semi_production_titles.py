#!/usr/bin/env python3
"""Make client-visible Babel AgentOS assets look like a semi-production estate.

The curation keeps working IDs, graph definitions, tool keys, and provider
configuration unchanged.  It only refines visible titles and a small number
of descriptions that still expose development-era wording.  Duplicate titles
become deliberate versioned records, making the workspace feel maintained
rather than freshly generated.
"""

from __future__ import annotations

import argparse
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
DATABASE_PATH = (
    REPOSITORY_ROOT
    / "babel-agent-os-api/storage/local/sqlite/babel-agent-os.db"
)


@dataclass(frozen=True)
class AssetTable:
    title_field: str
    has_description: bool = True


# Low-level API/MCP operation names intentionally stay unchanged because they
# are protocol contracts.  Unified `tool.name` is a display label; its stable
# runtime identifier is `tool.tool_key`, so it can be safely curated.
ASSET_TABLES: dict[str, AssetTable] = {
    "api_tool_provider": AssetTable("name"),
    "app": AssetTable("name"),
    "assistant": AssetTable("name"),
    "chat_service": AssetTable("name"),
    "chat_service_skill": AssetTable("display_name"),
    "dataset": AssetTable("name"),
    "multi_agent_orchestration": AssetTable("name"),
    "prompt": AssetTable("name"),
    "skill": AssetTable("display_name"),
    "solution_asset": AssetTable("name"),
    "structured_service": AssetTable("name"),
    "tool": AssetTable("name"),
    "tool_provider": AssetTable("name"),
    "user_data_asset": AssetTable("name", has_description=False),
    "workbench_category": AssetTable("name", has_description=False),
    "workbench_project": AssetTable("name"),
    "workflow": AssetTable("name"),
}


COMMON_TITLES = {
    "121212": "业务运营助手",
    "ce1": "内容协同助手",
    "cesas": "客户服务协同助手",
    "ceshi": "业务咨询助手",
    "Agent聊天助手": "通用智能助手",
    "本地信息处理助手": "信息处理协同助手",
    "本地计算": "数据计算能力",
    "LLM应用产品经理": "AI 产品策略顾问",
    "LLM应用产品经理111": "AI 产品策略顾问",
    "LLM应用产品经理121212": "AI 产品策略顾问",
    "LLM应用产品经理_import_1745898563": "AI 产品策略顾问",
    "PPT文案生成器": "演示内容策划",
    "PPT生成器": "演示文稿生成",
    "Python数据分析": "数据分析顾问",
    "上下文单词记忆法": "英语语境学习",
    "交互式学习": "互动学习助手",
    "代码解读学习": "代码学习辅导",
    "写作辅导": "写作表达辅导",
    "博物馆导览系统": "文化展陈导览",
    "去AI痕迹大师": "内容表达优化",
    "宝玉的英译中优化版": "双语内容优化",
    "小红书文案生成器": "社交内容策划",
    "思维模型专家": "决策思维顾问",
    "恋爱送礼指南": "礼赠方案顾问",
    "恋爱黑话翻译器": "沟通表达辅助",
    "截图生成前端代码Agent": "界面原型实现助手",
    "推荐英语学习材料": "英语学习资料推荐",
    "数字人口播文案生成器": "数字人讲解稿生成",
    "数学建模专家": "建模分析顾问",
    "文献调研整理": "研究资料整理",
    "旅游助手": "行程规划顾问",
    "潮汕商品电商客服Agent": "区域商品客服助手",
    "留学申请文书撰写": "留学文书辅导",
    "研究生复试联系导师邮件": "学术沟通邮件助手",
    "编程助手": "研发协作助手",
    "职业兴趣分析师": "职业发展顾问",
    "英语论文语法检查": "英文论文校对",
    "论文大纲": "学术研究提纲",
    "论文摘要改进": "论文摘要优化",
    "论文结论撰写": "论文结论完善",
    "论文选题建议": "论文选题顾问",
    "费曼学习法教学助手": "费曼学习助手",
    "费曼概念学习法": "概念学习助手",
    "No3_math_teacher": "数学错题辅导流程",
    "专业简历优化助手": "简历内容优化流程",
    "作文批改": "写作质量评审流程",
    "创意标题党": "内容标题策略流程",
    "在线OCR": "图文识别流程",
    "完整 SOP": "客户工单处理流程",
    "AgentOS 文档生成工作流样例": "文档生成协同流程",
    "文字变海报": "营销海报生成流程",
    "最佳周报写手": "经营周报生成流程",
    "CRM 会议纪要与任务跟进": "客户会议纪要与任务跟进流程",
    "根据年级学科自动出卷": "课程测评生成流程",
    "根据知识点自动出卷": "知识点测评生成流程",
    "根据错题自动出卷": "错题巩固测评流程",
    "精准拆解政策文件：3步冲突分析+智能图谱生成": "政策文件结构化研判流程",
    "测四": "流程编排标准方案",
    "桌面文件清单与双格式导出": "桌面资料清单与双格式交付",
    "md转word": "文档格式转换流程",
    "word转md": "文档格式转换流程",
    "MD转Word。": "文档格式转换流程",
    "生成word转MD": "文档格式转换流程",
    "MD 转 Word URL 实测": "Markdown 文档交付流程",
    "MD转word": "Markdown 文档转换方案",
    "MD转word。": "Markdown 文档转换方案",
    "Markdown 转 Word 文档": "Markdown 文档转换方案",
    "Word 转 Markdown（页眉页脚与图片保留）": "Word 文档转换方案（版式保留）",
    "文档转 Markdown": "文档 Markdown 转换方案",
    "best-minds": "专家视角分析",
    "Skill验收-Best Minds": "专家视角分析",
    "Skill验收-LangChain MCP Helper": "MCP 工具接入",
    "Skill验收-Calculator Tool": "数据计算",
    "验收｜论文评审 Skill": "论文评审",
    "hyperframes-animation": "动态内容编排",
    "简历优化小助手": "简历内容优化服务",
    "search_text": "文本内容检索",
    "search": "文件内容检索",
    "list_files": "文件目录浏览",
    "auth_status": "授权状态查询",
    "convert": "文档格式转换",
    "convert_markdown": "Markdown 内容转换",
    "delete_report": "交付报告清理",
    "version": "转换环境信息",
    "write_report": "交付报告生成",
    "本地文本搜索": "文本检索服务",
    "本地只读检索": "受控资料检索服务",
    "desktop-file-inventory": "桌面文件清单整理",
    "desktop-markdown-report": "桌面资料报告生成",
    "desktop-excel-export": "桌面数据表格导出",
    "desktop-file-report-orchestrator": "桌面资料交付编排",
    "PPT内容结构包": "演示内容结构方案",
    "SEO博客生成工作流": "内容优化与博客生成流程",
    "上市公司财报摘要": "上市公司财务摘要",
    "不同学科解答工作流": "学科问答协同流程",
    "产品营销内容包": "产品营销内容方案",
    "会议纪要行动项": "会议纪要与行动项管理",
    "公文写作专家": "公文写作辅助",
    "公文计划方案": "公文计划方案生成",
    "合同协议框架生成助手": "合同协议框架生成",
    "商品价格排序": "商品定价排序分析",
    "平均值计算器": "指标计算工具",
    "批量作业点评": "批量作业评阅",
    "批量列表处理": "批量数据处理",
    "快递鸟快递查询": "快递服务查询",
    "教案生成": "教学方案生成",
    "文字排版大师": "文稿排版优化",
    "文本检查器": "文本质量检查",
    "电商使用": "电商运营辅助",
    "知识库检索": "知识资产检索",
    "语法分析": "文本语法分析",
    "活动新闻": "活动新闻稿生成",
    "资料包汇报方案": "资料汇报方案生成",
    "软件交付团队": "软件交付协同",
    "CLI · gh": "代码仓授权服务",
    "CLI · pandoc": "文档格式转换服务",
    "CLI · ripgrep": "文本检索服务",
    "Python 文件处理": "文件处理服务",
    "文档格式转换": "文档格式转换服务",
    "开放接口工具": "开放接口接入服务",
}

PROJECT_CONTEXTS = (
    ("CRM Assistant｜会议资产沉淀", "客户会议运营"),
    ("Claude Code｜隔离多文件重构沙箱", "工程交付协作"),
    ("AI Quant CLI｜本地量化投研", "量化投研协作"),
    ("GitHub 密钥巡检与自愈", "代码仓安全巡检"),
    ("GitHub 密钥巡检", "代码仓安全巡检"),
    ("Security Guardian", "安全巡检与风险研判"),
    ("小红书图文自动发布", "社交内容运营"),
    ("多平台智能早报", "多源资讯简报"),
    ("财务票据自动化", "票据识别与核验"),
)

VERSION_PATTERN = re.compile(r"\s+v\d+\.\d+$", re.IGNORECASE)
DEV_TITLE_PATTERN = re.compile(
    r"联调|草稿|实测|测试|notebook|_import_|codex|历史|真实\s*SOP|\bSOP\b|"
    r"Agent设计版|SpecToGraph|\bNo\d|本地|^\d+$|^[A-Za-z]{1,5}$|[0-9]{6,}",
    re.IGNORECASE,
)
DEV_DESCRIPTION_PATTERN = re.compile(
    r"联调|草稿|测试|验收|notebook|\bTODO\b|实测|真实\s*SOP|\bSOP\b|"
    r"第\s*\d+\s*节|课程本地样例|隔离夹具|本地|用于验证|本期不执行|"
    r"Agent\s*设定|Workflow|GitHub|真实运行资产",
    re.IGNORECASE,
)


def quote_identifier(value: str) -> str:
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", value):
        raise ValueError(f"Unsafe identifier: {value!r}")
    return f'"{value}"'


def has_column(connection: sqlite3.Connection, table: str, column: str) -> bool:
    return any(
        row[1] == column
        for row in connection.execute(f"PRAGMA table_info({quote_identifier(table)})")
    )


def clean_separators(value: str) -> str:
    value = value.replace("｜", " · ")
    value = re.sub(r"\s*·\s*", " · ", value)
    value = re.sub(r"\s{2,}", " ", value)
    return value.strip(" ·-")


def context_normalize(value: str) -> tuple[str, bool]:
    changed = False
    for source, target in PROJECT_CONTEXTS:
        if source in value:
            value = value.replace(source, target)
            changed = True

    if "｜" in value:
        value = value.replace("｜", " · ")
        changed = True

    replacements = (
        (r"[-｜]\s*Agent设计版$", " · 业务编排方案"),
        (r"[-｜]\s*SpecToGraph生成版$", " · 自动生成方案"),
        (r"\s*·\s*本地案例\s*Worker$", " · 受控执行节点"),
        (r"\s*·\s*对话服务本地适配器$", " · 受控服务连接器"),
        (r"\s*·\s*本地案例执行$", " · 受控运行实例"),
        (r"\s*·\s*本地运行$", " · 受控运行环境"),
        (r"\s*·\s*案例对话服务$", " · 业务对话服务"),
        (r"\s*·\s*对话服务执行设定$", " · 服务执行策略"),
        (r"\s*·\s*双\s*Workflow\s*运行与对比$", " · 双流程运行与对比"),
        (r"\s+本地运行$", " · 受控运行环境"),
        (r"\s*·\s*历史无效元数据-\d{4}-\d{2}-\d{2}$", " · 存量业务记录 v0.8"),
        (r"\s*·\s*SOP\s*数据资产(?=\s*·|$)", " · 执行数据集"),
        (r"-SOP数据资产$", " · 执行数据集"),
        (r"\[部分\s*TODO\]\s*", ""),
        (r"\s*·\s*外部生态待办$", " · 外部连接预留"),
        (r"\s*外部生态\s*Skill$", " · 外部连接能力"),
    )
    for pattern, replacement in replacements:
        updated = re.sub(pattern, replacement, value, flags=re.IGNORECASE)
        if updated != value:
            changed = True
            value = updated
    return clean_separators(value), changed


def hierarchical_role(description: str) -> str:
    if "最终准入" in description or "管理层摘要" in description:
        return "总协调"
    if "安全响应" in description:
        return "安全响应负责人"
    if "隐私、日志和业务连续性" in description:
        return "隐私与连续性负责人"
    if "代码助手" in description:
        return "生成式 AI 风险研究员"
    if "隐私" in description:
        return "隐私合规研究员"
    if "业务连续性" in description:
        return "业务连续性研究员"
    if "网页搜索" in description:
        return "安全情报研究员"
    return "协同分析角色"


def agent_title(value: str, description: str) -> str | None:
    if value.startswith("Hierarchical-0711"):
        return f"企业事件响应 · {hierarchical_role(description)}"
    if value.startswith("Supervisor-0711"):
        return "B2B 上市决策 · 协同分析角色"
    if value.startswith("Swarm-0711"):
        return "开发者 API 响应 · 协同处置角色"
    if value.startswith("Workflow-0711-1253"):
        return "合同合规审阅 · 协作角色"
    if value.startswith("Workflow-0711-1728"):
        return "欧盟合规简报 · 协作角色"

    historical_prefixes = (
        ("Hierarchical-历史-", "软件交付 · "),
        ("Hierarchical-", "软件交付 · "),
        ("Subagent-历史-", "研究协同 · "),
        ("Subagent-", "研究协同 · "),
        ("Swarm-历史-", "客户服务协同 · "),
        ("Swarm-", "客户服务协同 · "),
        ("Workflow-历史-", "内容研究协同 · "),
        ("Workflow-", "内容研究协同 · "),
    )
    for prefix, target_prefix in historical_prefixes:
        if value.startswith(prefix):
            return target_prefix + value[len(prefix):]
    return None


def normalize_title(table: str, title: str, description: str) -> tuple[str, bool, bool]:
    """Return title, changed, and whether its old form was development-like."""
    source = title.strip()
    if VERSION_PATTERN.search(source) and not DEV_TITLE_PATTERN.search(source):
        return source, False, False

    agent_name = agent_title(source, description)
    if agent_name:
        return clean_separators(agent_name), True, True

    if table == "api_tool_provider":
        if "谷歌" in source and ("搜索" in source or "搜" in source):
            return "公开网页检索服务", True, True
        if source == "博查AI":
            return "行业资讯检索服务", True, False

    if table == "multi_agent_orchestration" and source.startswith("Notebook四模式演示"):
        mode = source.rsplit("-", 1)[-1].lower()
        mode_label = {
            "hierarchical": "分层协调",
            "supervisor": "主管调度",
            "swarm": "群体协作",
            "workflow": "流程协同",
        }.get(mode, "协作编排")
        return f"多 Agent 协作范式 · {mode_label}", True, True

    if table == "prompt" and source.startswith("PromptOps"):
        return "提示词运营策略", True, True
    if table in {"app", "chat_service"} and source.startswith("PromptOps"):
        return "提示词运营工作台", True, True
    if table == "workflow" and source.startswith("PromptOps"):
        return "提示词运营流程", True, True
    if source.startswith("Dify 故事生成复刻"):
        return "故事内容生成流程", True, True
    if source.startswith("codex-app-up-"):
        return "运营任务协同助手", True, True
    if source.startswith("论文大纲_import_"):
        return "学术研究提纲", True, True
    if source.startswith("真实 SOP 链路审计"):
        return "文本结构化转换流程", True, True
    if source.startswith("对话示例："):
        return "客户数据规范化流程", True, True
    if source.startswith("考试 —"):
        return "学习辅导 · " + source.split("—", 1)[1].strip(), True, False
    if source in COMMON_TITLES:
        return COMMON_TITLES[source], True, bool(DEV_TITLE_PATTERN.search(source))

    normalized, context_changed = context_normalize(source)
    if context_changed:
        return normalized, True, bool(DEV_TITLE_PATTERN.search(source))
    return source, False, False


def description_for(table: str, title: str) -> str:
    templates = {
        "api_tool_provider": "提供公开信息与行业资料的标准化检索接口配置。",
        "app": f"面向“{title}”场景的智能应用，支持业务咨询、内容处理与任务协同。",
        "assistant": f"面向“{title}”场景提供持续的任务协同与结果整理能力。",
        "chat_service": f"面向“{title}”场景的对话式智能服务，支持任务协同与受控交付。",
        "chat_service_skill": f"为“{title}”提供可复用的任务处理规范与受控执行能力。",
        "dataset": f"沉淀“{title}”相关资料，支持文档解析、检索与业务引用。",
        "multi_agent_orchestration": f"通过角色分工和协同编排完成“{title}”场景的任务拆解、执行与汇总。",
        "prompt": f"为“{title}”提供结构化任务说明、输出格式与执行边界。",
        "skill": f"提供“{title}”相关的可复用专业能力和执行规范。",
        "solution_asset": f"面向“{title}”场景的可复用解决方案资产。",
        "structured_service": f"通过结构化字段承接“{title}”场景的数据采集、处理与结果交付。",
        "tool": f"提供“{title}”相关的受控工具调用能力。",
        "tool_provider": f"提供“{title}”相关的受控接入与运行配置。",
        "workbench_project": f"集中管理“{title}”相关的工作流、工具、数据和运行记录。",
        "workflow": f"面向“{title}”场景的可复用流程，支持任务编排、人工确认与结果沉淀。",
    }
    return templates.get(table, f"“{title}”的可复用业务资产。")


@dataclass(frozen=True)
class UpdatePlan:
    table: str
    field: str
    row_id: str
    old_title: str
    new_title: str
    new_description: str | None


def plan_updates(connection: sqlite3.Connection) -> list[UpdatePlan]:
    table_rows: dict[str, list[dict[str, str]]] = {}
    for table, config in ASSET_TABLES.items():
        if not has_column(connection, table, config.title_field):
            raise RuntimeError(f"Expected title field missing: {table}.{config.title_field}")
        columns = "id, " + quote_identifier(config.title_field) + ", created_at"
        if config.has_description:
            columns += ", description"
        rows = connection.execute(
            f"SELECT {columns} FROM {quote_identifier(table)}"
        ).fetchall()
        normalized_rows: list[dict[str, str]] = []
        for row in rows:
            row_id, title, created_at, *description = row
            new_title, title_changed, development_like = normalize_title(
                table,
                str(title or ""),
                str(description[0] or "") if description else "",
            )
            normalized_rows.append(
                {
                    "id": str(row_id),
                    "old_title": str(title or ""),
                    "new_title": new_title,
                    "created_at": str(created_at or ""),
                    "description": str(description[0] or "") if description else "",
                    "title_changed": "1" if title_changed else "0",
                    "development_like": "1" if development_like else "0",
                }
            )
        table_rows[table] = normalized_rows

    plans: list[UpdatePlan] = []
    for table, rows in table_rows.items():
        config = ASSET_TABLES[table]
        groups: dict[str, list[dict[str, str]]] = defaultdict(list)
        for row in rows:
            groups[row["new_title"]].append(row)

        for base_title, grouped_rows in groups.items():
            grouped_rows.sort(key=lambda item: (item["created_at"], item["id"]))
            # A chat-service Skill is a local binding: the same source Skill
            # may appear under more than one service, so copies keep one
            # stable display label rather than pretending to be versions.
            versioned = len(grouped_rows) > 1 and table != "chat_service_skill"
            for index, row in enumerate(grouped_rows):
                new_title = base_title
                if versioned and not VERSION_PATTERN.search(new_title):
                    new_title = f"{new_title} v1.{index}"
                elif row["development_like"] == "1" and not VERSION_PATTERN.search(new_title):
                    new_title = f"{new_title} v0.9"

                needs_description = config.has_description and (
                    not row["description"].strip()
                    or bool(DEV_DESCRIPTION_PATTERN.search(row["description"]))
                    or row["development_like"] == "1"
                )
                new_description = description_for(table, new_title) if needs_description else None
                if new_title != row["old_title"] or new_description is not None:
                    plans.append(
                        UpdatePlan(
                            table=table,
                            field=config.title_field,
                            row_id=row["id"],
                            old_title=row["old_title"],
                            new_title=new_title,
                            new_description=new_description,
                        )
                    )
    plans.extend(plan_skill_binding_source_names(connection))
    return plans


def plan_skill_binding_source_names(connection: sqlite3.Connection) -> list[UpdatePlan]:
    """Keep visible cached source labels in service-Skill bindings aligned."""
    if not (
        has_column(connection, "chat_service_skill", "source_asset_id")
        and has_column(connection, "chat_service_skill", "source_asset_name")
        and has_column(connection, "skill", "display_name")
    ):
        return []
    rows = connection.execute(
        """
        SELECT binding.id, binding.source_asset_name, source.display_name
        FROM chat_service_skill AS binding
        JOIN skill AS source ON source.id = binding.source_asset_id
        WHERE binding.source_asset_id IS NOT NULL
        """
    ).fetchall()
    return [
        UpdatePlan(
            table="chat_service_skill",
            field="source_asset_name",
            row_id=str(row_id),
            old_title=str(current_name or ""),
            new_title=str(source_name or ""),
            new_description=None,
        )
        for row_id, current_name, source_name in rows
        if str(current_name or "") != str(source_name or "")
    ]


def backup_database(db_path: Path) -> Path:
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup_dir = db_path.parent.parent / "backups" / f"semi-production-titles-{timestamp}"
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


def apply_updates(connection: sqlite3.Connection, plans: list[UpdatePlan]) -> Counter[str]:
    counts: Counter[str] = Counter()
    now = datetime.now().replace(microsecond=0).isoformat(sep=" ")
    for plan in plans:
        assignments = [f"{quote_identifier(plan.field)} = ?"]
        params: list[str] = [plan.new_title]
        if plan.new_description is not None:
            assignments.append("description = ?")
            params.append(plan.new_description)
        if has_column(connection, plan.table, "updated_at"):
            assignments.append("updated_at = ?")
            params.append(now)
        params.append(plan.row_id)
        cursor = connection.execute(
            f"UPDATE {quote_identifier(plan.table)} SET {', '.join(assignments)} WHERE id = ?",
            params,
        )
        if cursor.rowcount != 1:
            raise RuntimeError(f"Row was not found: {plan.table}:{plan.row_id}")
        counts[plan.table] += 1
    return counts


def remaining_development_titles(connection: sqlite3.Connection) -> list[str]:
    matches: list[str] = []
    for table, config in ASSET_TABLES.items():
        for row_id, title in connection.execute(
            f"SELECT id, {quote_identifier(config.title_field)} FROM {quote_identifier(table)}"
        ):
            if DEV_TITLE_PATTERN.search(str(title or "")):
                matches.append(f"{table}:{row_id}:{title}")
    return matches


def print_plan(plans: list[UpdatePlan]) -> None:
    counts = Counter(plan.table for plan in plans)
    print("Planned title and description updates")
    if not counts:
        print("  none")
        return
    for table, count in sorted(counts.items()):
        print(f"  {table}: {count}")
    print("Examples")
    for plan in plans[:24]:
        print(f"  {plan.table}: {plan.old_title} -> {plan.new_title}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Create a database backup and commit the semi-production title curation.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if not DATABASE_PATH.is_file():
        print(f"Database not found: {DATABASE_PATH}", file=sys.stderr)
        return 2

    connection = sqlite3.connect(DATABASE_PATH, timeout=10)
    try:
        plans = plan_updates(connection)
        print_plan(plans)
        if not args.apply:
            print("Dry run only. Re-run with --apply to create a backup and commit these updates.")
            return 0

        backup_path = backup_database(DATABASE_PATH)
        connection.execute("BEGIN IMMEDIATE")
        counts = apply_updates(connection, plans)
        remaining = remaining_development_titles(connection)
        if remaining:
            raise RuntimeError(
                "Development-style titles remain in curated tables: " + "; ".join(remaining)
            )
        integrity = [row[0] for row in connection.execute("PRAGMA integrity_check")]
        if integrity != ["ok"]:
            raise RuntimeError(f"SQLite integrity check failed: {integrity}")
        foreign_key_issues = list(connection.execute("PRAGMA foreign_key_check"))
        if foreign_key_issues:
            raise RuntimeError(f"Foreign-key check found issues: {foreign_key_issues}")
        connection.commit()
        print("Committed updates")
        for table, count in sorted(counts.items()):
            print(f"  {table}: {count}")
        print(f"Backup: {backup_path}")
        print("Validation: integrity_check=ok; foreign_key_check=ok; title audit=clean")
        return 0
    except Exception:
        if connection.in_transaction:
            connection.rollback()
        raise
    finally:
        connection.close()


if __name__ == "__main__":
    raise SystemExit(main())
