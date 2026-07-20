# pyright: reportCallIssue=false, reportAttributeAccessIssue=false, reportGeneralTypeIssues=false, reportArgumentType=false, reportReturnType=false
"""Native chat-service packages for the Agentic AI lessons 12--20.

The course projects are not merely diagrams: a user needs one conversational
entry point that carries the source-agent contract, references its node prompt,
and exposes the local-safe execution adapter.  This module adds that final
package without claiming that an external browser, Feishu, GitHub, ACP or
production connector has been executed.
"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256
from typing import Any

from sqlalchemy import select

from internal.entity.chat_service_entity import ChatServiceConfigType, ChatServiceStatus, DEFAULT_CHAT_SERVICE_CONFIG
from internal.extension.database_extension import db
from internal.model import (
    Account,
    ChatService,
    ChatServiceConfigVersion,
    Prompt,
    PromptVersion,
    Tool,
    ToolProvider,
    Workflow,
    WorkbenchProject,
    WorkbenchProjectAsset,
)
from internal.service.chat_service_memory_service import ChatServiceMemoryService
from internal.service.prompt_service import parse_markdown_sections


@dataclass(frozen=True)
class ChatCaseSpec:
    project_name: str
    case_name: str
    section: str
    source_contract: str
    role: str
    source_files: tuple[str, ...]
    stages: tuple[str, ...]
    safety_boundary: str
    opening_questions: tuple[str, ...]


CASE_SPECS: tuple[ChatCaseSpec, ...] = (
    ChatCaseSpec(
        "[部分 TODO] 小红书图文自动发布", "小红书图文自动发布", "12", "xhs-auto-publisher/SKILL.md",
        "发布前内容与人工审批协调员", ("SKILL.md",),
        ("校验内容与图片", "检查重复保护", "生成本地预览和审批单", "交接受控浏览器 Worker"),
        "只允许 dry run；二维码、登录、真实发布、账号 Cookie 均不得在本服务执行。",
        ("生成一份满足 10 标签、500 字和反转要求的本地预览", "检查这份内容是否会触发重复保护"),
    ),
    ChatCaseSpec(
        "[部分 TODO] 财务票据自动化", "财务票据自动化", "13", "financial-automation/README.md + SKILL.md",
        "本地票据结构化与复核协调员", ("README.md", "config/rules.yaml", "SKILL.md"),
        ("校验本地票据", "提取 OCR/原生文本字段", "规则校验和复核路由", "生成 Bitable 写入计划并本地回读"),
        "只处理脱敏本地样例；飞书 OAuth、附件上传、写表和真实回读不得声称已完成。",
        ("处理一份本地票据并生成复核队列", "给我 Bitable 写入计划，但不要写入飞书"),
    ),
    ChatCaseSpec(
        "[部分 TODO] 多平台智能早报", "多平台智能早报", "14", "morning-newspaper/skills/morning-newspaper-assistant-skill/SKILL.md",
        "三关口早报编排协调员", ("SKILL.md", "references/editorial_rules.md"),
        ("本地候选去重", "标题粗筛", "中文成稿", "Top10 精排", "生成 HTML 预览"),
        "只使用本地候选；不联网采集、不建 cron、不启动 8510 服务、不投递邮件或飞书。",
        ("根据本地候选生成 Top10 早报预览", "检查三道编辑关口和 HTML 预览是否完整"),
    ),
    ChatCaseSpec(
        "[部分 TODO] CRM Assistant｜会议资产沉淀", "CRM Assistant｜会议资产沉淀", "15", "CRM-Assistant/skills/crm-assistant/SKILL.md",
        "会议到 CRM 资产沉淀协调员", ("SKILL.md", "references/llm_prompt_template.md", "references/llm_output_schema.md"),
        ("接入并标准化会议材料", "提取客户/商机信号", "生成策略和跟进", "保护强值并写入本地 CRM 数据资产"),
        "只使用脱敏本地会议材料和本地数据资产；飞书凭据、附件和 Bitable 写入需要单独授权。",
        ("把会议纪要整理为客户、商机和跟进事项", "检查本轮弱值是否会覆盖既有强值"),
    ),
    ChatCaseSpec(
        "[部分 TODO] Claude Code｜隔离多文件重构沙箱", "Claude Code｜隔离多文件重构沙箱", "16–17", "claude-code/multi-file-refactor/*/CLAUDE.md",
        "隔离重构审阅与验证协调员", ("financial-automation/CLAUDE.md",),
        ("复制隔离夹具", "分析依赖与重复调用", "执行限定重构验证", "保留 diff 和测试证据"),
        "只对临时夹具提出或执行受限操作；禁止访问用户工作树、git commit、push 或 PR。",
        ("审阅隔离夹具的重构证据", "列出测试和 diff 审核要点，不要修改我的仓库"),
    ),
    ChatCaseSpec(
        "[部分 TODO] AI Quant CLI｜本地量化投研", "AI Quant CLI｜本地量化投研", "18", "ai-quant-cli/CLAUDE.md",
        "本地量化投研 DAG 协调员", ("CLAUDE.md", "BUILD_PLAN.md"),
        ("解析合并三表", "校验会计恒等式", "并行准备图表和人工研判", "检查 findings 闸门", "汇编 HTML 报告"),
        "只用课程自带 PDF 和本地产物；不调用在线 LLM API，研判必须附报表科目与期间证据。",
        ("检查这份本地投研报告的会计恒等式和 findings 证据", "说明 L4 研判闸门还缺什么，不要编造研判"),
    ),
    ChatCaseSpec(
        "[部分 TODO] GitHub 密钥巡检与自愈", "GitHub 密钥巡检与自愈", "19", "github-secret-auditor/skills/github-secret-auditor/SKILL.md",
        "只读密钥巡检编排协调员", ("SKILL.md", "templates/run_skill_prompt.md", "templates/acp_steer_prompt.md"),
        ("锁定授权范围", "脱敏只读扫描", "形成任务包和风险判断", "人工审批", "复检与报告"),
        "首版只读且 allow_push=false；禁止完整密钥、修复、commit、push、PR 或未授权仓库访问。",
        ("对授权夹具做只读密钥巡检并脱敏汇报", "解释为什么当前不能执行修复或推送"),
    ),
    ChatCaseSpec(
        "[部分 TODO] Security Guardian", "Security Guardian", "20", "security-guardian/README.md + lesson20_architecture.md",
        "只读安全治理协调员", ("README.md", "lesson20_architecture.md", "checklists/OpenClaw生产上线安全核查表.md"),
        ("锁定只读证据范围", "采集并脱敏", "风险研判", "人工治理建议", "独立复检"),
        "不读取真实密钥、不自动变更生产配置；建议、人工执行和复检状态必须明确分离。",
        ("基于脱敏证据生成安全治理建议", "给我一份不修改生产配置的复检清单"),
    ),
)


def _one(model: Any, *conditions: Any) -> Any | None:
    return db.session.execute(select(model).where(*conditions)).scalar_one_or_none()


def _prompt_name(spec: ChatCaseSpec) -> str:
    return f"{spec.case_name}｜对话服务执行设定"


def _prompt_text(spec: ChatCaseSpec) -> str:
    stages = "\n".join(f"{index}. {stage}" for index, stage in enumerate(spec.stages, 1))
    sources = "、".join(spec.source_files)
    return f"""# {spec.case_name} 对话服务执行设定

## 来源与职责

你是{spec.role}。执行语义以源项目 `{spec.source_contract}` 为准；本次已将其设定映射为 Babel AgentOS 的 SOP 数据资产、双 Workflow、对话服务和本地适配工具。需要追溯时优先查看源资料：{sources}。

## 目标

先澄清用户输入是否属于本案例，再以同一 SOP 和样例契约组织流程。回答必须说明当前完成到的阶段、可核验产物、未执行的外部动作及下一步人工审核点。

## 标准流程

{stages}

## 输出规则

- 优先调用已绑定的本地案例工具，使用其返回的结构化证据；不可将“写入计划”描述成外部系统已写入。
- 若已发布且验证通过的 Workflow 可用，使用对应 Workflow；其余 Workflow 仅作为 SOP 结构与人工审核依据，不得谎称已由通用运行时执行。
- 输出中保留输入、关键规则断言、运行状态、产物路径或证据标识，以及人工审核清单。
- 不暴露密钥、Cookie、Token、完整票据或未经脱敏的会议材料。

## 硬性安全边界

{spec.safety_boundary}
"""


def _ensure_prompt(account: Account, spec: ChatCaseSpec) -> Prompt:
    prompt = _one(Prompt, Prompt.account_id == account.id, Prompt.name == _prompt_name(spec))
    if prompt is None:
        prompt = Prompt(account_id=account.id, name=_prompt_name(spec))
        db.session.add(prompt)
        db.session.flush()
    content = _prompt_text(spec)
    prompt.description = f"第 {spec.section} 节对话服务的源项目 Prompt/Agent 设定，绑定 SOP 和本地安全边界。"
    prompt.tags = ["agentic-ai", f"lesson-{spec.section}", "chat-service", "source-contract"]
    prompt.draft_content = content
    prompt.status = "published"
    version = _one(PromptVersion, PromptVersion.prompt_id == prompt.id, PromptVersion.version_number == 1)
    if version is None:
        version = PromptVersion(
            prompt_id=prompt.id,
            account_id=account.id,
            version_number=1,
            content=content,
            commit_message="从 Agentic AI 源项目设定初始化对话服务执行契约",
            structure=parse_markdown_sections(content),
        )
        db.session.add(version)
        db.session.flush()
    elif version.content != content:
        version.content = content
        version.commit_message = "同步 Agentic AI 源项目设定与安全边界"
        version.structure = parse_markdown_sections(content)
    prompt.default_version_id = version.id
    db.session.flush()
    return prompt


def _ensure_local_adapter(account: Account, spec: ChatCaseSpec, existing: ToolProvider | None) -> tuple[ToolProvider, Tool]:
    provider = existing
    if provider is None:
        provider = _one(ToolProvider, ToolProvider.account_id == account.id, ToolProvider.name == f"{spec.case_name}｜对话服务本地适配器")
    if provider is None:
        provider = ToolProvider(account_id=account.id, name=f"{spec.case_name}｜对话服务本地适配器", source_type="worker")
        db.session.add(provider)
        db.session.flush()
    provider.source_type = "worker"
    provider.status = "active"
    provider.transport = "local_fixture"
    provider.description = "仅运行课程本地样例或隔离夹具；对话服务通过它读取可复现的结构化案例证据。"
    provider.config = {"case": spec.case_name, "section": spec.section, "source_contract": spec.source_contract, "external_calls": False, "safety_boundary": spec.safety_boundary}
    tool_key = f"agentic_{sha256(spec.case_name.encode()).hexdigest()[:12]}_local_case"
    tool = _one(Tool, Tool.provider_id == provider.id, Tool.tool_key == tool_key)
    if tool is None:
        tool = Tool(account_id=account.id, provider_id=provider.id, tool_key=tool_key, source_type="worker")
        db.session.add(tool)
    tool.name = f"{spec.case_name}｜本地案例执行"
    tool.description = "受控本地样例执行/证据读取入口；外部生态动作始终返回待人工处理。"
    tool.status = "active"
    tool.enabled = True
    tool.method = "LOCAL_FIXTURE"
    tool.input_schema = {"type": "object", "properties": {"input": {"type": "object"}, "mode": {"type": "string", "enum": ["dry_run", "read_only", "local_fixture"]}}, "required": ["input"]}
    tool.tool_metadata = {"case": spec.case_name, "safety_boundary": spec.safety_boundary, "runtime_status": "adapter_registered", "todo": "通用对话运行时尚未实现 worker 协议调用；工具绑定可审计，真实外部调用不启用。"}
    db.session.flush()
    return provider, tool


def _agents_markdown(spec: ChatCaseSpec, prompt: Prompt, tool: Tool, workflows: list[Workflow]) -> str:
    workflow_lines = "\n".join(
        f"- `{workflow.name}`：{'可绑定的已发布路线' if workflow.status == 'published' and workflow.is_debug_passed else '仅 SOP/本地证据路线，待通用运行时验收'}"
        for workflow in workflows
    )
    return f"""# {spec.case_name} 对话服务

## 身份与真源

你是{spec.role}。本服务的主设定引用 Prompt「{prompt.name}」；共同真源是项目内的 SOP 数据资产。不得脱离该 SOP 自行改变输入、硬规则或安全边界。

## 资产组装

- 已绑定工具：`{tool.name}`（仅 `{tool.method}`，不得改写为外部执行器）。
- 对应双 Workflow：
{workflow_lines}
- 每次回复先指出会使用哪条路线、其可运行状态和是否需要人工审核。

## 执行规则

1. 先检查输入与 SOP 硬约束；缺失时只追问必要字段。
2. 请求本地工具时，采用 `dry_run`、`read_only` 或 `local_fixture`，不得要求或记录真实凭据。
3. 将工具结果拆成：已完成、待人工审核、外部生态 TODO；不得混写。
4. 如果 Workflow 尚未通过通用运行时验证，展示其节点/参数与已有本地证据，但不能声称已由 Workflow 执行。
5. 输出须包含关键断言、证据/产物、错误状态（如有）和下一步。

## 禁止事项

{spec.safety_boundary}
"""


def _ensure_chat_service(account: Account, spec: ChatCaseSpec, prompt: Prompt, provider: ToolProvider, tool: Tool, workflows: list[Workflow]) -> ChatService:
    name = f"{spec.case_name}｜案例对话服务"
    service = _one(ChatService, ChatService.account_id == account.id, ChatService.name == name)
    if service is None:
        service = ChatService(account_id=account.id, name=name, icon="", status=ChatServiceStatus.DRAFT)
        db.session.add(service)
        db.session.flush()
    service.description = f"第 {spec.section} 节的对话入口：源项目 Agent 设定 + SOP + 双 Workflow + 本地安全工具。"
    service.status = ChatServiceStatus.DRAFT
    service.chat_service_config_id = None
    config = _one(ChatServiceConfigVersion, ChatServiceConfigVersion.chat_service_id == service.id, ChatServiceConfigVersion.config_type == ChatServiceConfigType.DRAFT)
    if config is None:
        config = ChatServiceConfigVersion(chat_service_id=service.id, version=0, config_type=ChatServiceConfigType.DRAFT)
        db.session.add(config)
        db.session.flush()
    config_data = deepcopy(DEFAULT_CHAT_SERVICE_CONFIG)
    config_data.update({
        "preset_prompt": prompt.draft_content,
        "prompt_reference": {"enabled": True, "prompt_id": str(prompt.id), "version_id": str(prompt.default_version_id)},
        "tools": [{"type": "provider_tool", "provider_id": str(provider.id), "tool_id": str(tool.id), "params": {}}],
        "workflows": [str(workflow.id) for workflow in workflows],
        "opening_statement": f"我是{spec.role}。我会按项目 SOP 组织本地安全案例，并明确区分已完成、待审核和外部 TODO。",
        "opening_questions": list(spec.opening_questions),
        "long_term_memory": {"enable": False},
        "review_config": {"enable": True, "keywords": ["发布", "写入", "commit", "push", "生产配置"], "inputs_config": {"enable": False, "preset_response": ""}, "outputs_config": {"enable": False}},
    })
    for key, value in config_data.items():
        if hasattr(config, key):
            setattr(config, key, value)
    service.draft_chat_service_config_id = config.id
    db.session.flush()
    memory_service = ChatServiceMemoryService(db)
    memory_service.update_agents(service.id, _agents_markdown(spec, prompt, tool, workflows), account)
    return service


def _project_assets(project_id: Any) -> list[WorkbenchProjectAsset]:
    return db.session.execute(select(WorkbenchProjectAsset).where(WorkbenchProjectAsset.project_id == project_id).order_by(WorkbenchProjectAsset.sort_order)).scalars().all()


def register_case_chat_services(account: Account) -> list[dict[str, Any]]:
    """Create or refresh the eight project chat-service end points.

    Existing project assets are retained and each project gets exactly one
    Prompt, one chat service, and one visible local-safe tool provider.
    """
    results: list[dict[str, Any]] = []
    for spec in CASE_SPECS:
        project = _one(WorkbenchProject, WorkbenchProject.owner_id == account.id, WorkbenchProject.name == spec.project_name, WorkbenchProject.status == "active")
        if project is None:
            raise RuntimeError(f"project must be registered before chat service: {spec.project_name}")
        assets = _project_assets(project.id)
        workflow_ids = [asset.asset_id for asset in assets if asset.asset_type == "workflow"]
        workflows = db.session.execute(select(Workflow).where(Workflow.account_id == account.id, Workflow.id.in_(workflow_ids))).scalars().all()
        if len(workflows) != 2:
            raise RuntimeError(f"{spec.project_name}: expected two workflows, got {len(workflows)}")
        existing_provider_id = next((asset.asset_id for asset in assets if asset.asset_type == "tool_provider"), None)
        existing_provider = _one(ToolProvider, ToolProvider.account_id == account.id, ToolProvider.id == existing_provider_id) if existing_provider_id else None
        prompt = _ensure_prompt(account, spec)
        provider, tool = _ensure_local_adapter(account, spec, existing_provider)
        service = _ensure_chat_service(account, spec, prompt, provider, tool, workflows)
        refs = [(asset.asset_type, asset.asset_id, asset.role) for asset in assets if asset.asset_type not in {"prompt", "chat_service", "tool_provider"}]
        refs.extend([("prompt", prompt.id, "chat_service_agent_prompt"), ("tool_provider", provider.id, "chat_service_local_adapter"), ("chat_service", service.id, "case_conversational_entry")])
        db.session.query(WorkbenchProjectAsset).filter(WorkbenchProjectAsset.project_id == project.id).delete()
        for index, (asset_type, asset_id, role) in enumerate(refs):
            db.session.add(WorkbenchProjectAsset(project_id=project.id, asset_type=asset_type, asset_id=asset_id, role=role, sort_order=index))
        db.session.flush()
        results.append({"project": project.name, "chat_service_id": str(service.id), "chat_service": service.name, "prompt_id": str(prompt.id), "tool_provider_id": str(provider.id), "tool_id": str(tool.id), "workflow_count": len(workflows), "status": service.status})
    db.session.commit()
    return results
