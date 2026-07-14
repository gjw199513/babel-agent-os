#!/usr/bin/env python
# -*- coding: utf-8 -*-
import hashlib
import json
import os
import re
import tempfile
import time
import zipfile
from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, cast
from uuid import UUID
from uuid import uuid4

from injector import inject
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.output_parsers import JsonOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableLambda
from pydantic import BaseModel, Field
from sqlalchemy import desc

from internal.core.agentos import SpecToGraphSupervisor
from internal.core.agentos.spec_to_graph_implementations import code_implementation
from internal.core.agentos.spec_to_graph_implementations import document_extract_code
from internal.core.agentos.spec_to_graph_implementations import header_footer_code
from internal.core.agentos.spec_to_graph_implementations import (
    implementation_dependencies,
)
from internal.core.agentos.spec_to_graph_implementations import json_transform_code
from internal.core.agentos.spec_to_graph_implementations import loop_candidate_code
from internal.core.agentos.spec_to_graph_implementations import passthrough_join_code
from internal.core.agentos.spec_to_graph_implementations import (
    validate_code_implementation,
)
from internal.core.agentos.spec_to_graph_implementations import word_parse_code
from internal.core.agentos.spec_to_graph_implementations import word_render_code
from internal.core.agentos.spec_to_graph_supervisor import (
    STAGE_AGENT_NAMES,
    STAGE_ORDER,
    run_autonomous_subagent,
)
from internal.core.file_extractor.file_extractor import FileExtractor
from internal.core.workflow import Workflow as WorkflowTool
from internal.core.workflow.entities.node_entity import NodeStatus
from internal.core.workflow.entities.workflow_entity import WorkflowConfig
from internal.core.tools.builtin_tools.providers import BuiltinProviderManager
from internal.entity.workflow_entity import DEFAULT_WORKFLOW_CONFIG, WorkflowStatus
from internal.exception import (
    ForbiddenException,
    NotFoundException,
    ValidateErrorException,
)
from internal.lib.helper import convert_model_to_dict, datetime_to_timestamp
from internal.lib.id_generator import uuid7
from internal.model import (
    Account,
    ApiTool,
    Dataset,
    McpTool,
    SolutionAsset,
    SolutionAssetVersion,
    SpecToGraphTask,
    UserRuntimeConfig,
    UploadFile,
    Workflow,
    WorkflowGraphVersion,
)
from internal.task.dispatcher import TaskDispatcher
from internal.task.spec_to_graph_task import (
    run_spec_to_graph_preview,
    run_spec_to_graph_preview_task,
)
from prompts.spec_to_graph_prompts import CONVERSATION_ASSET_SUMMARY
from prompts.spec_to_graph_prompts import DEFAULT_MODEL_PARAMETERS
from prompts.spec_to_graph_prompts import DEEPAGENT_COMPILER_PLAN
from prompts.spec_to_graph_prompts import EXECUTION_DETAIL_QUESTION_LABELS
from prompts.spec_to_graph_prompts import FALLBACK_HINTS
from prompts.spec_to_graph_prompts import HARD_GATE_FIELDS
from prompts.spec_to_graph_prompts import LLM_NODE_PROMPT_TEMPLATE
from prompts.spec_to_graph_prompts import MEMORY_PROMPT_CONTRACT
from prompts.spec_to_graph_prompts import NODE_CLASSIFICATION_RULES
from prompts.spec_to_graph_prompts import PREFLIGHT_FIELD_RENDER_LABELS
from prompts.spec_to_graph_prompts import PREFLIGHT_MISSING_MESSAGE
from prompts.spec_to_graph_prompts import PREFLIGHT_QUESTION_LABELS
from prompts.spec_to_graph_prompts import PREFLIGHT_SUCCESS_MESSAGE
from prompts.spec_to_graph_prompts import PREVIEW_CHANGE_SUMMARY
from prompts.spec_to_graph_prompts import SECTION_KEYWORDS
from prompts.spec_to_graph_prompts import SPEC_TO_GRAPH_LONG_CHAIN_PROMPTS
from prompts.spec_to_graph_prompts import UNSTRUCTURED_STEP_HINT
from prompts.spec_to_graph_prompts import WORKFLOW_ICON
from pkg.paginator import Paginator, PaginatorReq
from pkg.sqlalchemy import SQLAlchemy
from .base_service import BaseService
from .language_model_service import LanguageModelService


def _clean_text(value: object) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _clean_error(value: object) -> str:
    return (_clean_text(value) or "未知执行错误")[:1000]


class RequirementExtraction(BaseModel):
    """Structured contract for the constrained requirement-understanding branch."""

    goal: str = Field(
        default="",
        description="用户明确想解决的业务目标；缺失时返回空字符串，不得猜测。",
    )
    input_source: str = Field(
        default="",
        description="流程实际接收的输入、文档、文件或数据；缺失时返回空字符串。",
    )
    expected_output: str = Field(
        default="",
        description="用户明确要求的最终交付结果；缺失时返回空字符串。",
    )
    key_steps: list[str] = Field(
        default_factory=list,
        description="从用户描述中抽取的可执行动作，保持原始顺序，不得补写未提及的实现细节。",
    )


class InterviewQuestionSpec(BaseModel):
    """A model-authored follow-up question constrained to known fields."""

    field: str = Field(description="只能使用允许的核心字段或执行细节字段名")
    question: str = Field(description="结合当前 SOP 缺口生成的一句追问")
    rationale: str = Field(default="", description="为什么这一项会影响可执行性")
    stage: str = Field(default="interview_loop")


class AutonomousInterviewPlan(BaseModel):
    """Structured output owned by the autonomous SOP interview subagent."""

    goal: str = Field(default="")
    input_source: str = Field(default="")
    expected_output: str = Field(default="")
    key_steps: list[str] = Field(default_factory=list)
    execution_detail_fields: list[str] = Field(default_factory=list)
    confirmed_execution_details: dict[str, str] = Field(default_factory=dict)
    questions: list[InterviewQuestionSpec] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)


def _first_non_empty_line(text: str) -> str:
    for line in text.splitlines():
        value = line.strip(" #*-:\t")
        if value:
            return value[:120]
    return ""


def _extract_section(
    text: str, keywords: list[str], explicit_only: bool = False
) -> str:
    lines = text.splitlines()
    for index, line in enumerate(lines):
        stripped = line.strip()
        if not stripped:
            continue
        explicit_match = any(
            re.match(rf"^[#\s*\-0-9.、:：]*{re.escape(keyword)}\s*[:：]", stripped)
            for keyword in keywords
        )
        if explicit_match or (
            not explicit_only and any(keyword in stripped for keyword in keywords)
        ):
            value = re.sub(r"^[#\s*\-0-9.、:：]+", "", stripped)
            value = re.sub(
                r"^(目标|目的|输入|输出|产出|步骤|流程|需求|结果|标准|来源)\s*[:：]?",
                "",
                value,
            )
            if value and not any(value == keyword for keyword in keywords):
                return value[:180]
            for next_line in lines[index + 1 : index + 4]:
                next_value = next_line.strip(" #*-:\t")
                if next_value:
                    return next_value[:180]
    return ""


def _has_explicit_section(text: str, keywords: list[str]) -> bool:
    for line in text.splitlines():
        stripped = line.strip(" #*-0123456789.、)\t")
        if not stripped:
            continue
        if any(
            re.match(rf"^{re.escape(keyword)}\s*[:：]", stripped)
            for keyword in keywords
        ):
            return True
    return False


def _has_any_explicit_core_section(text: str) -> bool:
    return any(
        _has_explicit_section(text, SECTION_KEYWORDS[field])
        for field in ["goal", "input_source", "expected_output", "key_steps"]
    )


def _split_sentences(text: str) -> list[str]:
    candidates = re.split(r"[。！？!?；;\n]+", text)
    return [item.strip(" ，,、\t") for item in candidates if item.strip(" ，,、\t")]


def _extract_input_source(text: str) -> str:
    patterns = [
        r"(?:把|将)(?:我的)?([^，。,；;\n]{2,40}?(?:Word文件|MD文件|PDF|文档|文件|文本|数据))",
        r"([^，。,；;\n]{0,20}?(?:Word文件|PDF|文档|文件|文本|数据))",
    ]
    for pattern in patterns:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            value = match.group(1).strip(" 我的这个一个")
            if value:
                return value[:120]
    return ""


def _extract_expected_output(text: str) -> str:
    for sentence in _split_sentences(text):
        if not re.search(r"(输出|生成|产出|得到|改成|转成|转换成)", sentence):
            continue
        value = sentence.strip()
        if "输出" in value:
            return value[:180]
        if re.search(
            r"(MD|Markdown|报告|结果|表格|摘要|方案|草稿|JSON|流程图|工作流)",
            value,
            flags=re.IGNORECASE,
        ):
            return value[:180]
    return ""


def _extract_steps(text: str) -> list[str]:
    steps: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        match = re.match(
            r"^(?:[-*]|\d+[.、)]|第[一二三四五六七八九十]+步[:：]?)\s*(.+)$", stripped
        )
        if match:
            value = match.group(1).strip()
            if value and value not in steps:
                steps.append(value[:120])

    if len(steps) >= 2:
        return steps[:8]

    if _has_any_explicit_core_section(text):
        return steps

    for sentence in _split_sentences(text):
        value = sentence.strip()
        if len(value) < 8:
            continue
        if re.search(
            r"(需要|只需要|如果|遇到|同时|先|然后|再|最后|处理|保留|去掉|删除|提取|转换|改成|输出|生成|解析|清理|识别)",
            value,
        ):
            value = re.sub(
                r"^(同时|并且|另外|然后|再|最后|如果|遇到)\s*[，,]?", "", value
            ).strip()
            if value and value not in steps:
                steps.append(value[:120])
        if len(steps) >= 8:
            break

    if len(steps) >= 2:
        return steps[:8]

    split_candidates = re.split(
        r"(?:先|然后|再|最后|接着|其次|第一|第二|第三|第四|第五)", text
    )
    for item in split_candidates:
        value = item.strip(" ，,。；;\n\t")
        if len(value) >= 8 and value not in steps:
            steps.append(value[:120])
        if len(steps) >= 8:
            break
    return steps


def _normalize_conversation(conversation: object) -> list[dict[str, Any]]:
    if not isinstance(conversation, list):
        return []
    normalized = []
    for index, item in enumerate(conversation, start=1):
        if not isinstance(item, dict):
            continue
        field = _clean_text(item.get("field"))
        question = _clean_text(item.get("question"))
        answer = _clean_text(item.get("answer"))
        if not answer:
            continue
        status = item.get("status") or "answered"
        if re.search(r"(跳过|skip|不知道|以后再说|待定)", answer, flags=re.IGNORECASE):
            status = "open_question"
        normalized.append(
            {
                "round": item.get("round") or index,
                "stage": item.get("stage") or "interview_loop",
                "field": field,
                "label": _clean_text(item.get("label"))
                or PREFLIGHT_FIELD_RENDER_LABELS.get(field, field),
                "question": question,
                "answer": answer,
                "status": status,
            }
        )
    return normalized


def _conversation_to_supplement(conversation: object) -> str:
    lines = []
    for item in _normalize_conversation(conversation):
        if item["status"] != "answered":
            continue
        field = item["field"]
        label = _clean_text(
            PREFLIGHT_FIELD_RENDER_LABELS.get(field) or item.get("label") or field
        )
        answer = re.sub(rf"^{re.escape(label)}\s*[:：]\s*", "", item["answer"]).strip()
        if field == "key_steps":
            lines.append(f"{label}：")
            for step_index, step in enumerate(
                _extract_steps(answer) or [answer], start=1
            ):
                lines.append(f"{step_index}. {step}")
        elif label:
            lines.append(f"{label}：{answer}")
    return "\n".join(lines)


def _build_conversation_memory(conversation: object) -> dict[str, Any]:
    turns = _normalize_conversation(conversation)
    answered = [item for item in turns if item["status"] == "answered"]
    open_questions = [item for item in turns if item["status"] == "open_question"]
    confirmed_fields = sorted({item["field"] for item in answered if item.get("field")})
    summary_parts = []
    if confirmed_fields:
        summary_parts.append(f"已确认字段：{', '.join(confirmed_fields)}")
    if open_questions:
        summary_parts.append(f"待定问题：{len(open_questions)} 个")
    if not summary_parts:
        summary_parts.append("暂无访谈记忆")
    return {
        "type": "spec_to_graph_conversation_memory",
        "turn_count": len(turns),
        "answered_count": len(answered),
        "open_question_count": len(open_questions),
        "confirmed_fields": confirmed_fields,
        "summary": "；".join(summary_parts),
        "turns": turns,
        "open_questions": open_questions,
    }


def _answered_fields(conversation: object) -> set[str]:
    return {
        item["field"]
        for item in _normalize_conversation(conversation)
        if item["status"] == "answered" and item.get("field")
    }


def _conversation_answer_map(conversation: object) -> dict[str, str]:
    return {
        item["field"]: item["answer"]
        for item in _normalize_conversation(conversation)
        if item["status"] == "answered" and item.get("field")
    }


def _is_word_to_markdown_request(
    text: str, recognized: dict[str, Any] | None = None
) -> bool:
    haystack = text
    if recognized:
        haystack = "\n".join(
            [
                text,
                _clean_text(recognized.get("goal")),
                _clean_text(recognized.get("input_source")),
                _clean_text(recognized.get("expected_output")),
            ]
        )
    return bool(
        re.search(r"(Word|docx|DOCX|doc)", haystack, flags=re.IGNORECASE)
        and re.search(r"(MD|Markdown|md)", haystack, flags=re.IGNORECASE)
        and re.search(r"(改成|转成|转换|输出|生成)", haystack)
    )


def _build_capability_plan(text: str, recognized: dict[str, Any]) -> dict[str, Any]:
    required_capabilities: list[dict[str, Any]] = []
    execution_fields: list[str] = []

    is_word_to_markdown = _is_word_to_markdown_request(text, recognized)
    if is_word_to_markdown:
        required_capabilities.extend(
            [
                {
                    "capability_id": "parse_word_document",
                    "label": "解析 Word 文档",
                    "kind": "document_processing",
                    "status": "ready_code",
                    "reason": "使用已安装的 python-docx 生成完整代码节点，读取正文、样式、表格和图片关系。",
                },
                {
                    "capability_id": "convert_word_to_markdown",
                    "label": "Word 转 Markdown",
                    "kind": "format_conversion",
                    "status": "ready_code",
                    "reason": "生成完整 Markdown 渲染代码并声明输入输出，不依赖占位实现。",
                },
            ]
        )
        execution_fields.extend(["heading_mapping", "conversion_library"])
        if re.search(r"(页眉|页脚)", text):
            required_capabilities.append(
                {
                    "capability_id": "remove_headers_footers",
                    "label": "页眉页脚处理",
                    "kind": "document_cleaning",
                    "status": "ready_code_after_confirmation",
                    "reason": "需要明确删除范围，避免误删正文。",
                }
            )
            execution_fields.append("header_footer_policy")
        if re.search(r"(图片|图像|插图)", text):
            required_capabilities.append(
                {
                    "capability_id": "preserve_images",
                    "label": "图片资产保留",
                    "kind": "asset_handling",
                    "status": "ready_code_after_confirmation",
                    "reason": "需要明确图片保存位置和 Markdown 引用方式。",
                }
            )
            execution_fields.append("image_output_dir")
        execution_fields.append("output_delivery")

    if not is_word_to_markdown:
        steps_text = "\n".join(recognized.get("key_steps") or [])
        if re.search(
            r"(调用|API|发送|搜索|采集|爬取|工具)", steps_text, flags=re.IGNORECASE
        ):
            execution_fields.append("external_tool_binding")
        if re.search(r"(知识库|资料库|检索|召回)", steps_text):
            execution_fields.append("dataset_binding")

    available_tools: list[dict[str, Any]] = []
    missing_capabilities: list[dict[str, Any]] = []
    return {
        "runtime": DEEPAGENT_COMPILER_PLAN["runtime"],
        "upgrade_path": DEEPAGENT_COMPILER_PLAN["upgrade_path"],
        "required_capabilities": required_capabilities,
        "available_tools": available_tools,
        "missing_capabilities": missing_capabilities,
        "execution_detail_fields": list(dict.fromkeys(execution_fields)),
        "can_compile_executable_graph": not missing_capabilities,
    }


def _slugify_tool_name(name: str) -> str:
    ascii_name = re.sub(r"[^a-zA-Z0-9_]+", "_", name.lower()).strip("_")
    if not ascii_name or not re.match(r"^[a-zA-Z_]", ascii_name):
        ascii_name = f"agentos_{uuid4().hex[:8]}"
    return ascii_name[:42]


def _variable_ref(node_id: str, name: str) -> dict[str, Any]:
    return {
        "type": "ref",
        "content": {
            "ref_node_id": node_id,
            "ref_var_name": name,
        },
    }


def _literal_value(content: str = "") -> dict[str, Any]:
    return {
        "type": "literal",
        "content": content,
    }


def _variable(
    name: str,
    description: str,
    value: dict[str, Any],
    required: bool = True,
    variable_type: str = "string",
    meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    variable = {
        "name": name,
        "description": description[:1024],
        "required": required,
        "type": variable_type,
        "value": value,
    }
    if meta:
        variable["meta"] = meta
    return variable


def _mermaid_label(value: str) -> str:
    label = _clean_text(value)
    label = re.sub(r"^(\d+)[.、)]\s*", r"步骤\1：", label)
    label = re.sub(r"\s+", " ", label)
    return label.replace('"', "'")[:64]


def _parse_tool_binding(answer: str) -> dict[str, Any]:
    try:
        value = __import__("json").loads(answer)
    except (TypeError, ValueError):
        value = {}
        for key in ("type", "provider_id", "tool_id"):
            match = re.search(
                rf"{key}\s*[:：=]\s*([^,，;；\s]+)", answer, flags=re.IGNORECASE
            )
            if match:
                value[key] = match.group(1).strip()
    if not isinstance(value, dict):
        return {}
    binding = {
        "type": _clean_text(value.get("type")),
        "provider_id": _clean_text(value.get("provider_id")),
        "tool_id": _clean_text(value.get("tool_id")),
        "params": value.get("params") if isinstance(value.get("params"), dict) else {},
    }
    return (
        binding
        if all(binding[key] for key in ("type", "provider_id", "tool_id"))
        else {}
    )


def _parse_dataset_ids(answer: str) -> list[str]:
    ids = re.findall(r"[0-9a-fA-F]{8}-[0-9a-fA-F-]{27,36}", answer)
    return list(dict.fromkeys(ids))


@inject
@dataclass
class SpecToGraphService(BaseService):
    """AgentOS Spec-to-Graph MVP 服务。"""

    db: SQLAlchemy
    language_model_service: LanguageModelService
    task_dispatcher: TaskDispatcher
    builtin_provider_manager: BuiltinProviderManager
    file_extractor: FileExtractor

    TASK_STALE_AFTER = timedelta(minutes=15)

    def preflight(
        self, data: dict[str, Any], account: Account | None = None
    ) -> dict[str, Any]:
        result = self._run_preflight(data, account)
        result["orchestration"] = self._build_preflight_orchestration(result)
        return result

    def import_sop_material(
        self, data: dict[str, Any], account: Account
    ) -> dict[str, Any]:
        """Normalize an uploaded document or local Skill package into import text.

        The original file remains in the existing account-scoped upload store; this
        method only produces the bounded textual source that enters the chat
        session. ZIP extraction deliberately reads a manifest/SKILL.md only and
        never executes package content.
        """
        file_key = _clean_text(data.get("file_key"))
        if not file_key:
            raise ValidateErrorException("请先上传导入素材")
        upload_file = (
            self.db.session.query(UploadFile)
            .filter(UploadFile.key == file_key, UploadFile.account_id == account.id)
            .first()
        )
        if not upload_file:
            raise NotFoundException("导入素材不存在或无权访问")
        name = _clean_text(upload_file.name)
        extension = _clean_text(upload_file.extension).lower()
        is_skill = _clean_text(data.get("kind")).lower() == "skill"
        if extension == "zip" or name.lower().endswith(".zip"):
            source_text, skill_manifest = self._read_skill_package(upload_file)
            return {
                "source_text": source_text,
                "input_type": "skill_text",
                "material": {
                    "file_key": file_key,
                    "file_name": name,
                    "kind": "skill_package",
                    "manifest": skill_manifest,
                },
            }
        try:
            source_text = _clean_text(
                self.file_extractor.load(upload_file, return_text=True, is_unstructured=False)
            )
        except Exception:
            source_text = _clean_text(
                self.file_extractor.load(upload_file, return_text=True, is_unstructured=True)
            )
        if not source_text:
            raise ValidateErrorException("未能从该素材提取可导入文本")
        return {
            "source_text": source_text,
            "input_type": "skill_text" if is_skill or name.lower().endswith("skill.md") else "sop",
            "material": {
                "file_key": file_key,
                "file_name": name,
                "kind": "skill" if is_skill else "document",
            },
        }

    def _read_skill_package(self, upload_file: UploadFile) -> tuple[str, dict[str, Any]]:
        max_entries = 300
        max_uncompressed_size = 5 * 1024 * 1024
        with tempfile.TemporaryDirectory(prefix="sop-skill-") as temp_dir:
            archive_path = os.path.join(temp_dir, "package.zip")
            self.file_extractor.storage_service_factory.get_storage_service().download_file(
                str(upload_file.key), archive_path
            )
            try:
                with zipfile.ZipFile(archive_path) as archive:
                    entries = [item for item in archive.infolist() if not item.is_dir()]
                    if len(entries) > max_entries:
                        raise ValidateErrorException("Skill 包文件数量超出导入限制")
                    total_size = sum(item.file_size for item in entries)
                    if total_size > max_uncompressed_size:
                        raise ValidateErrorException("Skill 包解压后内容超出导入限制")
                    unsafe = [
                        item.filename
                        for item in entries
                        if os.path.isabs(item.filename)
                        or ".." in item.filename.replace("\\", "/").split("/")
                    ]
                    if unsafe:
                        raise ValidateErrorException("Skill 包包含不安全的文件路径")
                    skill_entries = [
                        item
                        for item in entries
                        if item.filename.replace("\\", "/").lower().endswith("skill.md")
                    ]
                    if not skill_entries:
                        raise ValidateErrorException("Skill ZIP 中未找到 SKILL.md")
                    skill_entry = sorted(skill_entries, key=lambda item: (item.filename.count("/"), item.filename))[0]
                    source_text = archive.read(skill_entry).decode("utf-8-sig", errors="replace").strip()
            except zipfile.BadZipFile:
                raise ValidateErrorException("Skill ZIP 无法读取") from None
        if not source_text:
            raise ValidateErrorException("Skill.md 为空，无法导入")
        return source_text, {
            "skill_entry": skill_entry.filename,
            "file_count": len(entries),
            "files": [item.filename for item in entries[:50]],
        }

    # SOP 导入会话复用 SpecToGraphTask 持久化原始素材、对话记忆、预览任务和体验运行。
    # 这样首期不新增一套会话表，也不让浏览器本地状态成为唯一记忆来源。
    def create_sop_import_session(
        self, data: dict[str, Any], account: Account
    ) -> dict[str, Any]:
        payload = self._normalize_sop_import_payload(data)
        preflight = self.preflight(payload, account)
        task = SpecToGraphTask(
            account_id=account.id,
            status="chatting",
            current_step=self._sop_current_step(preflight),
            request_payload=payload,
            checkpoint={"preflight": preflight, "messages": []},
            progress={},
            result={},
        )
        with self.db.auto_commit():
            self.db.session.add(task)
        return self._dump_sop_import_session(task, preflight)

    def get_sop_import_session(
        self, session_id: UUID, account: Account
    ) -> dict[str, Any]:
        task = self._get_sop_import_session(session_id, account)
        preflight = dict((task.checkpoint or {}).get("preflight") or {})
        if not preflight:
            preflight = self.preflight(dict(task.request_payload or {}), account)
        return self._dump_sop_import_session(task, preflight)

    def chat_sop_import_session(
        self, session_id: UUID, data: dict[str, Any], account: Account
    ) -> dict[str, Any]:
        task = self._get_sop_import_session(session_id, account)
        payload = self._normalize_sop_import_payload(
            {**dict(task.request_payload or {}), **data}
        )
        previous = dict((task.checkpoint or {}).get("preflight") or {})
        conversations = list(payload.get("conversation") or [])
        message = _clean_text(data.get("message"))
        if message:
            next_question = self._next_sop_question(previous)
            conversations.append(
                {
                    "round": int(
                        (previous.get("conversation_turn") or {}).get("round") or 0
                    )
                    + 1,
                    "stage": (next_question or {}).get("stage", "conversation"),
                    "field": (next_question or {}).get("field", "supplement"),
                    "label": (next_question or {}).get("label", "补充说明"),
                    "question": (next_question or {}).get("question", ""),
                    "answer": message,
                    "status": "answered",
                }
            )
        payload["conversation"] = conversations
        # `message` is an interaction command rather than SOP source material.
        # Keeping it in the persisted request makes a later replay look like a
        # fresh source change, and can incorrectly reuse a stale preview.
        payload.pop("message", None)
        payload.pop("preflight_snapshot", None)
        preflight = self.preflight(payload, account)
        checkpoint = dict(task.checkpoint or {})
        # Any conversational amendment changes the compiler input.  The old
        # graph and its experience result are only a historical artifact and
        # must never be confirmed as if they matched the new dialogue memory.
        if message:
            checkpoint.pop("preview_task_id", None)
            checkpoint.pop("experience", None)
        checkpoint.update({"preflight": preflight})
        with self.db.auto_commit():
            task.request_payload = payload
            task.checkpoint = checkpoint
            task.status = "chatting"
            task.current_step = self._sop_current_step(preflight)
            task.updated_at = datetime.now()
        return self._dump_sop_import_session(task, preflight)

    def create_sop_import_preview(
        self, session_id: UUID, account: Account
    ) -> dict[str, Any]:
        session = self._get_sop_import_session(session_id, account)
        preflight = dict((session.checkpoint or {}).get("preflight") or {})
        if not preflight:
            preflight = self.preflight(dict(session.request_payload or {}), account)
        if not preflight.get("can_generate_graph"):
            raise ValidateErrorException("请先回答当前关键问题，再生成流程预览")
        preview_task = self.create_preview_task(
            dict(session.request_payload or {}), account
        )
        checkpoint = dict(session.checkpoint or {})
        checkpoint["preview_task_id"] = preview_task["task_id"]
        with self.db.auto_commit():
            session.status = "previewing"
            session.current_step = "graph_compiler"
            session.checkpoint = checkpoint
            session.updated_at = datetime.now()
        return {
            "session": self._dump_sop_import_session(session, preflight),
            "preview_task": preview_task,
        }

    def run_sop_import_experience(
        self, session_id: UUID, data: dict[str, Any], account: Account
    ) -> dict[str, Any]:
        """Run the unpersisted candidate graph through the same WorkflowTool runtime."""
        session = self._get_sop_import_session(session_id, account)
        checkpoint = dict(session.checkpoint or {})
        preview_task_id = _clean_text(checkpoint.get("preview_task_id"))
        if not preview_task_id:
            raise ValidateErrorException("请先生成并完成流程预览")
        try:
            preview_task = self._get_preview_task(UUID(preview_task_id), account)
        except (TypeError, ValueError):
            raise ValidateErrorException("预览任务标识无效") from None
        if preview_task.status != "completed" or not isinstance(preview_task.result, dict):
            raise ValidateErrorException("流程预览尚未完成或仍需修复")
        preview = dict(preview_task.result)
        draft_graph = preview.get("draft_graph") or {}
        nodes = draft_graph.get("nodes") if isinstance(draft_graph, dict) else None
        edges = draft_graph.get("edges") if isinstance(draft_graph, dict) else None
        if not isinstance(nodes, list) or not isinstance(edges, list):
            raise ValidateErrorException("候选流程缺少可执行 DSL")

        inputs = data.get("inputs") if isinstance(data.get("inputs"), dict) else {}
        human_decisions = inputs.get("__human_decisions")
        run_config = (
            {"configurable": {"human_decisions": human_decisions}}
            if isinstance(human_decisions, dict)
            else None
        )
        workflow_tool = WorkflowTool(
            workflow_config=WorkflowConfig(
                account_id=cast(UUID, account.id),
                name="sop_import_preview",
                description="SOP 导入候选流程体验运行",
                nodes=nodes,
                edges=edges,
            )
        )
        node_results: list[dict[str, Any]] = []
        error = ""
        human_pending: dict[str, Any] = {}
        started_at = time.perf_counter()
        try:
            for chunk in workflow_tool.stream(inputs, config=run_config):
                if not isinstance(chunk, dict) or not chunk:
                    continue
                state = chunk[next(iter(chunk))]
                if not isinstance(state, dict):
                    continue
                for node_result in state.get("node_results", []) or []:
                    result = cast(dict[str, Any], convert_model_to_dict(node_result))
                    node_results.append(result)
                    if _clean_text(result.get("status")) == NodeStatus.FAILED.value:
                        error = _clean_error(result.get("error"))
                        break
                    if _clean_text(result.get("status")) == NodeStatus.WAITING.value:
                        human_pending = dict(
                            (result.get("outputs") or {}).get("request") or {}
                        )
                        break
                if error:
                    break
        except Exception as exc:  # noqa: BLE001 - experience boundary normalizes runner failures
            error = _clean_error(exc)

        output = {}
        if node_results:
            output = dict(node_results[-1].get("outputs") or {})
        experience = {
            "status": "failed" if error else "waiting" if human_pending else "succeeded",
            "inputs": inputs,
            "node_results": node_results,
            "output": output,
            "error": error,
            "human_pending": human_pending,
            "latency_ms": round((time.perf_counter() - started_at) * 1000),
            "preview_task_id": preview_task_id,
            "draft_graph_hash": self._graph_hash(draft_graph),
            "ran_at": datetime.now().isoformat(),
        }
        checkpoint["experience"] = experience
        with self.db.auto_commit():
            session.checkpoint = checkpoint
            session.status = (
                "ready_to_confirm"
                if not error and not human_pending
                else "experience_waiting"
                if human_pending
                else "experience_failed"
            )
            session.current_step = (
                "confirm"
                if not error and not human_pending
                else "human_confirmation"
                if human_pending
                else "repair"
            )
            session.updated_at = datetime.now()
        return experience

    def confirm_sop_import_session(
        self, session_id: UUID, data: dict[str, Any], account: Account
    ) -> dict[str, Any]:
        session = self._get_sop_import_session(session_id, account)
        checkpoint = dict(session.checkpoint or {})
        experience = dict(checkpoint.get("experience") or {})
        if experience.get("status") != "succeeded":
            raise ValidateErrorException("请先完成并确认候选流程的体验运行")
        payload = {
            **dict(session.request_payload or {}),
            **data,
            "preview_task_id": checkpoint.get("preview_task_id"),
            "graph_confirmed": True,
            # These fields are assigned by the SOP route, never trusted from
            # the browser.  They make the persisted asset provenance auditable
            # and prevent a generic preview from claiming it came from SOP.
            "entrypoint": "sop_import",
            "sop_session_id": str(session.id),
            "sop_preview_task_id": checkpoint.get("preview_task_id"),
        }
        result = self.confirm_preview(payload, account)
        with self.db.auto_commit():
            session.status = "confirmed"
            session.current_step = "completed"
            session.result = result
            session.updated_at = datetime.now()
        return result

    def _get_sop_import_session(self, session_id: UUID, account: Account) -> Any:
        task = self._get_preview_task(session_id, account)
        if task.status not in {
            "chatting",
            "previewing",
            "experience_failed",
            "experience_waiting",
            "ready_to_confirm",
            "confirmed",
        }:
            raise ValidateErrorException("当前任务不是 SOP 导入会话")
        return task

    @staticmethod
    def _normalize_sop_import_payload(data: dict[str, Any]) -> dict[str, Any]:
        payload = dict(data)
        payload["source_text"] = _clean_text(payload.get("source_text"))
        payload["supplement_text"] = _clean_text(payload.get("supplement_text"))
        payload["input_type"] = _clean_text(payload.get("input_type")) or "sop"
        # `input_type` describes the submitted material (sop/skill_text/markdown)
        # while `entrypoint` records the server route that created the session.
        # Keeping them separate prevents a generic Workflow preview from being
        # mislabeled as an SOP import by copying a client field.
        payload["entrypoint"] = "sop_import"
        payload["conversation"] = _normalize_conversation(payload.get("conversation"))
        # SOP sessions use a dedicated DeepAgent interview.  The generic
        # preflight endpoint keeps its explicit ``model`` mode for backwards
        # compatibility, while the SOP entrypoint is always autonomous when a
        # model runtime is supplied.
        payload["preflight_mode"] = (
            "deepagent_interview" if payload.get("model_config") else ""
        )
        return payload

    @staticmethod
    def _next_sop_question(preflight: dict[str, Any]) -> dict[str, Any] | None:
        questions = preflight.get("questions")
        if not isinstance(questions, list) or not questions:
            return None
        first = questions[0]
        return dict(first) if isinstance(first, dict) else None

    def _sop_current_step(self, preflight: dict[str, Any]) -> str:
        if preflight.get("can_generate_graph"):
            return "preview"
        question = self._next_sop_question(preflight)
        return _clean_text((question or {}).get("stage")) or "requirements"

    def _dump_sop_import_session(
        self, task: Any, preflight: dict[str, Any]
    ) -> dict[str, Any]:
        question = self._next_sop_question(preflight)
        recognized = preflight.get("recognized") or {}
        understood = "；".join(
            value
            for value in [
                _clean_text(recognized.get("goal")),
                _clean_text(recognized.get("input_source")),
                _clean_text(recognized.get("expected_output")),
            ]
            if value
        )
        assistant_message = (
            f"我已理解：{understood}。{_clean_text(question.get('question'))}"
            if question
            else (
                "需求和关键执行细节已足够，可以生成 Mermaid 流程预览。"
                if preflight.get("can_generate_graph")
                else "我正在整理你的 SOP。"
            )
        )
        checkpoint = dict(task.checkpoint or {})
        return {
            "session_id": str(task.id),
            "status": task.status,
            "current_step": task.current_step,
            "request": task.request_payload or {},
            "preflight": preflight,
            "memory": preflight.get("memory") or {},
            "next_question": question,
            "assistant_message": assistant_message,
            "can_generate_preview": bool(preflight.get("can_generate_graph")),
            "preview_task_id": checkpoint.get("preview_task_id"),
            "experience": checkpoint.get("experience") or {},
            "workflow": task.result or {},
            "created_at": datetime_to_timestamp(task.created_at),
            "updated_at": datetime_to_timestamp(task.updated_at),
        }

    @staticmethod
    def _graph_hash(graph: dict[str, Any]) -> str:
        body = json.dumps(graph, ensure_ascii=False, sort_keys=True, default=str)
        return hashlib.sha256(body.encode("utf-8")).hexdigest()

    def _run_preflight(
        self, data: dict[str, Any], account: Account | None = None
    ) -> dict[str, Any]:
        snapshot = data.get("preflight_snapshot")
        if self._is_current_preflight_snapshot(snapshot, data):
            return cast(dict[str, Any], snapshot)
        state = self._prepare_preflight_state(data)
        use_model = bool(
            account is not None
            and data.get("preflight_mode") in {"model", "deepagent_interview"}
        )
        if use_model and data.get("preflight_mode") == "deepagent_interview":
            state = self._extract_preflight_state_with_deepagent_interview(
                state, data, cast(Account, account)
            )
        elif use_model:
            state = self._extract_preflight_state_with_model(
                state, data, cast(Account, account)
            )
        else:
            state = self._extract_preflight_state(state)
            state["requirement_runtime"] = {
                "mode": "deterministic_fallback",
                "subagent": "RequirementSubAgent",
                "model": "",
            }
        result = self._finalize_preflight_state(state)
        if account is not None:
            self._attach_available_bindings(result, account)
        result["request_fingerprint"] = self._preflight_fingerprint(data)
        return result

    def _is_current_preflight_snapshot(
        self, snapshot: object, data: dict[str, Any]
    ) -> bool:
        if not isinstance(snapshot, dict):
            return False
        return bool(
            snapshot.get("request_fingerprint")
            and snapshot.get("request_fingerprint") == self._preflight_fingerprint(data)
            and isinstance(snapshot.get("recognized"), dict)
            and isinstance(snapshot.get("questions"), list)
            and isinstance(snapshot.get("capability_plan"), dict)
        )

    def _preflight_fingerprint(self, data: dict[str, Any]) -> str:
        payload = {
            "source_text": _clean_text(data.get("source_text")),
            "supplement_text": _clean_text(data.get("supplement_text")),
            "input_type": _clean_text(data.get("input_type")) or "text",
            "conversation": _normalize_conversation(data.get("conversation")),
            "model_config_id": self._requested_model_config_id(data),
            "preflight_mode": _clean_text(data.get("preflight_mode")),
        }
        serialized = json.dumps(
            payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        )
        return hashlib.sha256(serialized.encode("utf-8")).hexdigest()

    @staticmethod
    def _requested_model_config_id(data: dict[str, Any]) -> str:
        model_config = data.get("model_config")
        if not isinstance(model_config, dict):
            return ""
        return _clean_text(
            model_config.get("runtime_config_id") or model_config.get("config_id")
        )

    def _attach_available_bindings(
        self, preflight: dict[str, Any], account: Account
    ) -> None:
        """Auto-bind an unambiguous account-owned capability before asking the user."""
        resolved: dict[str, str] = {}
        steps_text = "\n".join(preflight.get("recognized", {}).get("key_steps", []))
        if "external_tool_binding" in preflight.get("execution_missing_fields", []):
            candidates = self._discover_tool_candidates(steps_text, account)
            if len(candidates) == 1:
                resolved["external_tool_binding"] = json.dumps(
                    candidates[0], ensure_ascii=False
                )
                preflight.get("capability_plan", {})["available_tools"] = candidates
        if "dataset_binding" in preflight.get("execution_missing_fields", []):
            datasets = (
                self.db.session.query(Dataset)
                .filter(Dataset.account_id == account.id)
                .all()
            )
            matched = [
                item
                for item in datasets
                if _clean_text(item.name) and _clean_text(item.name) in steps_text
            ]
            chosen = (
                matched if len(matched) == 1 else datasets if len(datasets) == 1 else []
            )
            if len(chosen) == 1:
                resolved["dataset_binding"] = f"dataset_id: {chosen[0].id}"
        if not resolved:
            return
        preflight["resolved_execution_details"] = resolved
        unresolved = [
            field
            for field in preflight.get("execution_missing_fields", [])
            if field not in resolved
        ]
        preflight["execution_missing_fields"] = unresolved
        preflight["missing_fields"] = [
            *preflight.get("hard_missing_fields", []),
            *unresolved,
        ]
        preflight["details_complete"] = not unresolved
        preflight["can_generate_graph"] = (
            bool(preflight.get("core_complete")) and not unresolved
        )
        preflight["questions"] = self._build_preflight_questions(
            preflight["missing_fields"], preflight.get("agent_questions")
        )
        preflight["conversation_turn"]["missing_fields"] = preflight["missing_fields"]
        preflight["conversation_turn"]["questions"] = preflight["questions"]
        if preflight["can_generate_graph"]:
            preflight["conversation_turn"]["stage"] = "preflight_complete"
            preflight["missing_summary"] = (
                "核心信息和执行细节均已确认，可以生成流程图。"
            )

    def _discover_tool_candidates(
        self, text: str, account: Account
    ) -> list[dict[str, Any]]:
        candidates: list[dict[str, Any]] = []
        for tool in (
            self.db.session.query(ApiTool)
            .filter(ApiTool.account_id == account.id)
            .all()
        ):
            candidates.append(
                {
                    "type": "api_tool",
                    "provider_id": str(tool.provider_id),
                    "tool_id": tool.name,
                    "name": tool.name,
                    "description": tool.description,
                    "params": {},
                }
            )
        for tool in (
            self.db.session.query(McpTool)
            .filter(McpTool.account_id == account.id)
            .all()
        ):
            candidates.append(
                {
                    "type": "mcp_tool",
                    "provider_id": str(tool.provider_id),
                    "tool_id": tool.name,
                    "name": tool.name,
                    "description": tool.description,
                    "params": {},
                }
            )
        for provider in self.builtin_provider_manager.get_providers():
            for tool_entity in provider.get_tool_entities():
                candidates.append(
                    {
                        "type": "builtin_tool",
                        "provider_id": provider.name,
                        "tool_id": tool_entity.name,
                        "name": tool_entity.name,
                        "description": tool_entity.description,
                        "params": {},
                    }
                )
        normalized = text.lower()
        exact_name_matches = [
            item
            for item in candidates
            if _clean_text(item.get("name"))
            and _clean_text(item.get("name")).lower() in normalized
        ]
        if len(exact_name_matches) == 1:
            return exact_name_matches
        matched = [
            item
            for item in candidates
            if any(
                token and token in normalized
                for token in re.findall(
                    r"[\u4e00-\u9fff]{2,}|[a-z0-9_]{3,}",
                    _clean_text(item.get("description")).lower(),
                )
            )
        ]
        if len(matched) == 1:
            return matched
        return candidates if len(candidates) == 1 else []

    def _build_preflight_chain(self):
        return (
            RunnableLambda(self._prepare_preflight_state)
            | RunnableLambda(self._extract_preflight_state)
            | RunnableLambda(self._finalize_preflight_state)
        )

    def _extract_preflight_state_with_deepagent_interview(
        self,
        state: dict[str, Any],
        data: dict[str, Any],
        account: Account,
    ) -> dict[str, Any]:
        """Use a real DeepAgent subagent to understand the SOP and plan questions.

        The subagent owns interpretation only.  It returns a typed interview
        plan; deterministic code below still enforces hard gates, known field
        names and the later Graph Validator.  This makes the SOP route
        autonomous without allowing model prose to silently become a graph.
        """

        model_config = self._resolve_model_config(data, account)
        if not model_config.get("runtime_config_id"):
            raise ValidateErrorException("未找到可用于 SOP 自主访谈的聊天模型运行配置")
        model = self.language_model_service.load_language_model(model_config)
        if not isinstance(model, BaseChatModel):
            raise ValidateErrorException("当前模型不支持 SOP 自主访谈")

        allowed_fields = [
            *HARD_GATE_FIELDS,
            *EXECUTION_DETAIL_QUESTION_LABELS.keys(),
        ]
        interview_prompt = ChatPromptTemplate.from_messages(
            [
                (
                    "system",
                    """你是 AgentOS SOP Import 的 InterviewSubAgent。
你只负责理解用户提供的 SOP、Skill 或自然语言说明，并规划下一轮最有价值的追问。
禁止编译工作流、生成代码、选择外部工具、提交资产或假装用户已经确认。
只返回结构化结果：
1. 从原文和已回答对话中抽取 goal、input_source、expected_output、key_steps；无法确认就留空。
2. execution_detail_fields 只能从允许字段中选择，只有会影响执行结果的细节才加入；confirmed_execution_details 只能记录原文或已回答对话中明确出现的字段和值。
3. questions 只提出当前最关键、尚未确认的问题，按优先级排序，最多 5 个；不要重复已经回答的字段。
4. 不要为了让流程看起来完整而猜测默认值；可以写 assumptions，但它们不是用户确认事实。
允许字段：{allowed_fields}""",
                ),
                (
                    "human",
                    "输入类型：{input_type}\n原始 SOP 与补充：\n{combined_text}\n\n已保存的访谈记忆：\n{conversation}",
                ),
            ]
        )
        prompt_input = {
            "input_type": _clean_text(data.get("input_type")) or "sop",
            "combined_text": state["combined_text"],
            "conversation": json.dumps(
                state.get("conversation", []), ensure_ascii=False
            ),
            "allowed_fields": ", ".join(allowed_fields),
        }

        def run_structured() -> AutonomousInterviewPlan:
            structured_model = model.with_structured_output(AutonomousInterviewPlan)
            try:
                parsed: object = (interview_prompt | structured_model).invoke(
                    prompt_input
                )
            except Exception:
                parser = JsonOutputParser(pydantic_object=AutonomousInterviewPlan)
                fallback_prompt = ChatPromptTemplate.from_messages(
                    [
                        *interview_prompt.messages,
                        (
                            "system",
                            "只返回合法 JSON，不要 Markdown 代码块。\n{format_instructions}",
                        ),
                    ]
                ).partial(format_instructions=parser.get_format_instructions())
                parsed = (fallback_prompt | model | parser).invoke(prompt_input)
            if isinstance(parsed, AutonomousInterviewPlan):
                return parsed
            if isinstance(parsed, dict):
                try:
                    return AutonomousInterviewPlan.model_validate(parsed)
                except Exception as exc:  # noqa: BLE001 - normalize provider output
                    raise ValidateErrorException(
                        f"SOP 自主访谈结构化结果无效：{_clean_error(exc)}"
                    ) from exc
            raise ValidateErrorException("SOP 自主访谈没有返回结构化结果")

        started_at = time.perf_counter()
        plan, runtime = run_autonomous_subagent(
            model=model,
            name="InterviewSubAgent",
            description="理解 SOP、识别未确认事实并生成受限动态追问；禁止编译图和提交资产。",
            system_prompt="""你是 SOP Import 的受限 Supervisor。必须调用 InterviewSubAgent 一次并等待其结构化结果。不要调用 general-purpose，不要自行回答问题，不要编译 Graph。""",
            user_prompt=json.dumps(
                {
                    "objective": "为 SOP 导入生成下一轮动态访谈计划",
                    "input_type": prompt_input["input_type"],
                    "conversation_turn_count": len(state.get("conversation", [])),
                },
                ensure_ascii=False,
            ),
            runner=run_structured,
        )

        recognized = {
            "goal": _clean_text(plan.goal)[:180],
            "input_source": _clean_text(plan.input_source)[:180],
            "expected_output": _clean_text(plan.expected_output)[:180],
            "key_steps": [
                value[:120]
                for value in dict.fromkeys(
                    _clean_text(item) for item in plan.key_steps
                )
                if value
            ][:8],
        }
        capability_plan = _build_capability_plan(
            state["combined_text"], recognized
        )
        model_execution_fields = [
            _clean_text(field)
            for field in plan.execution_detail_fields
            if _clean_text(field) in EXECUTION_DETAIL_QUESTION_LABELS
        ]
        capability_plan["execution_detail_fields"] = list(
            dict.fromkeys(
                [
                    *capability_plan.get("execution_detail_fields", []),
                    *model_execution_fields,
                ]
            )
        )
        confirmed_execution_details = {
            _clean_text(field): _clean_text(value)[:1000]
            for field, value in plan.confirmed_execution_details.items()
            if _clean_text(field) in EXECUTION_DETAIL_QUESTION_LABELS
            and _clean_text(value)
        }
        # Preserve execution facts explicitly written in the submitted SOP even
        # when a provider returns a valid plan without populating the optional
        # map.  This is evidence extraction, not a default: every value below
        # requires an explicit phrase in the source text.
        explicit_text = state["combined_text"]
        if (
            "heading_mapping" not in confirmed_execution_details
            and re.search(r"标题\s*1\s*[-到至]\s*6.*(?:#|映射)", explicit_text)
        ):
            confirmed_execution_details["heading_mapping"] = (
                "Word 标题 1-6 映射为 Markdown # 到 ######。"
            )
        if (
            "conversion_library" not in confirmed_execution_details
            and re.search(r"python-docx", explicit_text, flags=re.IGNORECASE)
        ):
            confirmed_execution_details["conversion_library"] = "使用 python-docx。"
        if (
            "header_footer_policy" not in confirmed_execution_details
            and re.search(r"删除(?:全部)?(?:的)?页眉页脚|去掉(?:全部)?页眉页脚", explicit_text)
        ):
            confirmed_execution_details["header_footer_policy"] = "删除全部页眉页脚，保留正文。"
        if (
            "image_output_dir" not in confirmed_execution_details
            and re.search(r"(?:图片|图像).{0,20}images/", explicit_text, flags=re.IGNORECASE)
        ):
            confirmed_execution_details["image_output_dir"] = (
                "图片保存到 images/，Markdown 使用相对路径。"
            )
        if (
            "output_delivery" not in confirmed_execution_details
            and re.search(r"(?:md|markdown).{0,30}(?:文件|图片清单)|图片清单.{0,30}(?:md|markdown)", explicit_text, flags=re.IGNORECASE)
        ):
            confirmed_execution_details["output_delivery"] = (
                "同时返回 Markdown 文件和图片清单。"
            )
        state["resolved_execution_details"] = confirmed_execution_details
        agent_questions = []
        for item in plan.questions:
            field = _clean_text(item.field)
            question = _clean_text(item.question)
            if field not in allowed_fields or not question:
                continue
            config = PREFLIGHT_QUESTION_LABELS.get(field) or EXECUTION_DETAIL_QUESTION_LABELS.get(field) or {}
            agent_questions.append(
                {
                    "field": field,
                    "label": config.get("label") or PREFLIGHT_FIELD_RENDER_LABELS.get(field, field),
                    "question": question[:500],
                    "options": config.get("options", []),
                    "stage": "interview_loop" if field in HARD_GATE_FIELDS else "execution_detail_interview",
                    "rationale": _clean_text(item.rationale)[:300],
                }
            )
        state["interview_assumptions"] = [
            _clean_text(item)[:300] for item in plan.assumptions if _clean_text(item)
        ][:5]
        # DeepAgent may still turn a sentence such as “输出格式还没想好”
        # into a plausible-looking answer.  Treat explicit uncertainty as a
        # user-owned open question; this guard is intentionally narrow and does
        # not replace the model's interpretation of ordinary natural language.
        uncertainty = re.search(
            r"(还没有想好|还没想好|未确定|没有确定|不确定|待定|尚未决定|没决定)",
            state["combined_text"],
            flags=re.IGNORECASE,
        )
        if uncertainty and re.search(
            r"(输出|产出|结果|格式|字段)", state["combined_text"], flags=re.IGNORECASE
        ):
            recognized["expected_output"] = ""
            agent_questions = [
                item for item in agent_questions if item.get("field") != "expected_output"
            ]
            agent_questions.insert(0, {
                "field": "expected_output",
                "label": PREFLIGHT_QUESTION_LABELS["expected_output"]["label"],
                "question": "输出格式和成功标准还没有确定。你希望结果以什么形式交付，必须包含哪些字段或内容？",
                "options": PREFLIGHT_QUESTION_LABELS["expected_output"]["options"],
                "stage": "interview_loop",
                "rationale": "用户明确表示输出格式尚未决定，不能将模型推测当成确认事实。",
            })
            recognized["key_steps"] = [
                step for step in recognized["key_steps"]
                if not (
                    re.search(r"(输入|输出|字段|格式|人工确认)", step)
                    and re.search(r"(确定|设计|决定|标记|定义|指定|规划)", step)
                )
            ]
            state["interview_assumptions"] = [
                *state.get("interview_assumptions", []),
                "输出格式或字段仍待用户确认",
            ][:5]
        state["recognized"] = recognized
        state["capability_plan"] = capability_plan
        state["agent_questions"] = agent_questions
        state["requirement_runtime"] = {
            **runtime,
            "mode": "deepagent_interview",
            "subagent": "InterviewSubAgent",
            "runtime_config_id": model_config.get("runtime_config_id", ""),
            "display_name": model_config.get("display_name", ""),
            "model": model_config.get("model", ""),
            "duration_ms": max(round((time.perf_counter() - started_at) * 1000), 1),
        }
        return state

    def _extract_preflight_state_with_model(
        self,
        state: dict[str, Any],
        data: dict[str, Any],
        account: Account,
    ) -> dict[str, Any]:
        """Run the real constrained RequirementSubAgent branch for UI preflight."""
        model_config = self._resolve_model_config(data, account)
        if not model_config.get("runtime_config_id"):
            raise ValidateErrorException("未找到可用于需求预检的聊天模型运行配置")
        model = self.language_model_service.load_language_model(model_config)
        if not isinstance(model, BaseChatModel):
            raise ValidateErrorException("当前模型不支持需求预检")

        prompt = ChatPromptTemplate.from_messages(
            [
                (
                    "system",
                    """你是 Spec-to-Graph 的 RequirementSubAgent，只负责需求理解与核心缺口识别。
严格输出 schema 中的四个字段。只抽取用户明确表达或可以从原句直接改写出的信息：
- 不生成流程图，不选择工具，不写代码，不回答用户的业务问题。
- goal、input_source、expected_output 缺失时返回空字符串，不得用通用占位语补齐。
- key_steps 只保留可执行动作，按原始顺序去重；不得把原因说明拆成伪步骤。
- 用户的访谈回答属于已确认信息，必须与原始说明合并理解。""",
                ),
                (
                    "human",
                    """输入类型：{input_type}
原始说明与已确认补充：
{combined_text}""",
                ),
            ]
        )
        prompt_input = {
            "input_type": _clean_text(data.get("input_type")) or "text",
            "combined_text": state["combined_text"],
        }

        parsed: object
        started_at = time.perf_counter()
        try:
            structured_model = model.with_structured_output(RequirementExtraction)
            parsed = (prompt | structured_model).invoke(prompt_input)
        except Exception:  # noqa: BLE001 - provider capability fallback still invokes the same model
            parser = JsonOutputParser(pydantic_object=RequirementExtraction)
            fallback_prompt = ChatPromptTemplate.from_messages(
                [
                    *prompt.messages,
                    (
                        "system",
                        "只返回合法 JSON，不要 Markdown 代码块。\n{format_instructions}",
                    ),
                ]
            ).partial(format_instructions=parser.get_format_instructions())
            try:
                parsed = (fallback_prompt | model | parser).invoke(prompt_input)
            except Exception as exc:  # noqa: BLE001 - surface the actual model failure
                raise ValidateErrorException(
                    f"需求预检模型执行失败：{_clean_error(exc)}"
                ) from exc

        if isinstance(parsed, RequirementExtraction):
            extraction = parsed
        elif isinstance(parsed, dict):
            try:
                extraction = RequirementExtraction.model_validate(parsed)
            except Exception as exc:  # noqa: BLE001 - normalize provider-specific parse errors
                raise ValidateErrorException(
                    f"需求预检结构化结果无效：{_clean_error(exc)}"
                ) from exc
        else:
            raise ValidateErrorException("需求预检模型没有返回结构化结果")

        state["recognized"] = {
            "goal": _clean_text(extraction.goal)[:180],
            "input_source": _clean_text(extraction.input_source)[:180],
            "expected_output": _clean_text(extraction.expected_output)[:180],
            "key_steps": [
                value[:120]
                for value in dict.fromkeys(
                    _clean_text(item) for item in extraction.key_steps
                )
                if value
            ][:8],
        }
        state["capability_plan"] = _build_capability_plan(
            state["combined_text"], state["recognized"]
        )
        state["requirement_runtime"] = {
            "mode": "model",
            "subagent": "RequirementSubAgent",
            "runtime": "langchain.structured_output",
            "runtime_config_id": model_config.get("runtime_config_id", ""),
            "display_name": model_config.get("display_name", ""),
            "model": model_config.get("model", ""),
            "duration_ms": max(round((time.perf_counter() - started_at) * 1000), 1),
        }
        return state

    def _prepare_preflight_state(self, data: dict[str, Any]) -> dict[str, Any]:
        source_text = _clean_text(data.get("source_text"))
        supplement_text = _clean_text(data.get("supplement_text"))
        conversation = _normalize_conversation(data.get("conversation"))
        memory = _build_conversation_memory(conversation)
        conversation_supplement = _conversation_to_supplement(conversation)
        combined_text = "\n\n".join(
            [
                item
                for item in [source_text, supplement_text, conversation_supplement]
                if item
            ]
        )
        if not combined_text:
            raise ValidateErrorException(
                "请输入 SOP、Markdown、长文本或纯文本 Skill 说明"
            )
        return {
            "source_text": source_text,
            "supplement_text": supplement_text,
            "conversation_supplement": conversation_supplement,
            "combined_text": combined_text,
            "conversation": conversation,
            "memory": memory,
        }

    def _extract_preflight_state(self, state: dict[str, Any]) -> dict[str, Any]:
        combined_text = state["combined_text"]
        goal = _extract_section(
            combined_text, SECTION_KEYWORDS["goal"], explicit_only=True
        )
        input_source = _extract_section(
            combined_text, SECTION_KEYWORDS["input_source"], explicit_only=True
        )
        expected_output = _extract_section(
            combined_text, SECTION_KEYWORDS["expected_output"], explicit_only=True
        )
        key_steps = _extract_steps(combined_text)

        has_structured_preflight = (
            _has_explicit_section(combined_text, SECTION_KEYWORDS["goal"])
            or _has_explicit_section(combined_text, SECTION_KEYWORDS["input_source"])
            or _has_explicit_section(combined_text, SECTION_KEYWORDS["key_steps"])
        )
        has_expected_output_section = _has_explicit_section(
            combined_text, SECTION_KEYWORDS["expected_output"]
        )

        if not goal and re.search(FALLBACK_HINTS["goal"], combined_text):
            goal = _first_non_empty_line(combined_text)
        if not input_source:
            input_source = _extract_input_source(combined_text)
        if not input_source and re.search(
            FALLBACK_HINTS["input_source"], combined_text
        ):
            input_source = "用户提供的文本、文档或数据"
        if not expected_output:
            expected_output = _extract_expected_output(combined_text)
        if (
            not expected_output
            and not (has_structured_preflight and not has_expected_output_section)
            and re.search(FALLBACK_HINTS["expected_output"], combined_text)
        ):
            expected_output = "结构化结果或工作流草稿"

        state["recognized"] = {
            "goal": goal,
            "input_source": input_source,
            "expected_output": expected_output,
            "key_steps": key_steps,
        }
        state["capability_plan"] = _build_capability_plan(
            combined_text, state["recognized"]
        )
        return state

    def _finalize_preflight_state(self, state: dict[str, Any]) -> dict[str, Any]:
        recognized = state["recognized"]
        hard_missing_fields = [
            field
            for field in HARD_GATE_FIELDS
            if not recognized[field]
            or (field == "key_steps" and len(recognized["key_steps"]) < 2)
        ]
        answered_fields = _answered_fields(state["conversation"])
        answered_fields.update(
            _clean_text(field)
            for field in (state.get("resolved_execution_details") or {})
            if _clean_text(field)
        )
        execution_missing_fields = [
            field
            for field in state["capability_plan"].get("execution_detail_fields", [])
            if field not in answered_fields
        ]
        missing_fields = hard_missing_fields + execution_missing_fields
        questions = self._build_preflight_questions(
            missing_fields, state.get("agent_questions")
        )
        conversation = state["conversation"]
        core_complete = len(hard_missing_fields) == 0
        details_complete = len(execution_missing_fields) == 0
        can_generate_graph = core_complete and details_complete
        missing_labels = [
            PREFLIGHT_FIELD_RENDER_LABELS.get(field, field)
            for field in (hard_missing_fields or execution_missing_fields)
        ]
        missing_summary = (
            f"还缺少{'核心信息' if hard_missing_fields else '执行细节'}："
            f"{'、'.join(missing_labels)}。请在下方一次性描述这些内容，我会自动归类后继续。"
            if missing_labels
            else "核心信息和执行细节均已确认，可以生成流程图。"
        )
        return {
            "can_generate": core_complete,
            "core_complete": core_complete,
            "details_complete": details_complete,
            "can_generate_graph": can_generate_graph,
            "missing_summary": missing_summary,
            "hard_gates": HARD_GATE_FIELDS,
            "missing_fields": missing_fields,
            "hard_missing_fields": hard_missing_fields,
            "execution_missing_fields": execution_missing_fields,
            "recognized": recognized,
            "resolved_execution_details": state.get("resolved_execution_details", {}),
            "requirement_runtime": state.get("requirement_runtime", {}),
            "interview_runtime": state.get("requirement_runtime", {}),
            "interview_assumptions": state.get("interview_assumptions", []),
            "agent_questions": state.get("agent_questions", []),
            "capability_plan": state["capability_plan"],
            "questions": questions,
            "conversation": conversation,
            "memory": state["memory"],
            "extraction_hint": UNSTRUCTURED_STEP_HINT,
            "compiler_plan": DEEPAGENT_COMPILER_PLAN,
            "conversation_turn": {
                "stage": (
                    "interview_loop"
                    if hard_missing_fields
                    else "execution_detail_interview"
                    if execution_missing_fields
                    else "preflight_complete"
                ),
                "round": len(conversation) + 1,
                "missing_fields": missing_fields,
                "questions": questions,
                "memory_summary": state["memory"]["summary"],
            },
            "message": PREFLIGHT_SUCCESS_MESSAGE
            if core_complete
            else PREFLIGHT_MISSING_MESSAGE,
        }

    def build_preview(
        self,
        data: dict[str, Any],
        account: Account | None = None,
        checkpoint: dict[str, Any] | None = None,
        progress_callback=None,
    ) -> dict[str, Any]:
        preflight = self._run_preflight(data, account)
        if not preflight["can_generate_graph"]:
            return {
                "can_generate": False,
                "status": "waiting_for_user",
                "preflight": preflight,
                "spec": {},
                "mermaid": "",
                "node_summaries": [],
                "node_notes": [],
                "change_summary": [],
                "validation_report": self._empty_validation_report(
                    "核心字段缺失，尚未进入 Graph Validator"
                ),
                "orchestration": self._build_preflight_orchestration(preflight),
            }

        if account is None:
            raise ValidateErrorException("DeepAgent Supervisor 需要当前用户上下文")

        model_config = self._resolve_model_config(data, account)
        if not model_config.get("runtime_config_id"):
            return self._build_paused_preview(
                preflight,
                "未找到可供 DeepAgent Supervisor 使用的聊天模型运行配置",
            )
        model = self.language_model_service.load_language_model(model_config)
        if not isinstance(model, BaseChatModel):
            return self._build_paused_preview(
                preflight, "当前聊天模型不支持 DeepAgent 工具调用"
            )

        callbacks = {
            "requirement": lambda _: {**preflight, "summary": "需求核心字段抽取完成"},
            "capability": lambda context: self._build_capability_stage(context),
            "execution_detail": lambda context: self._build_execution_detail_stage(
                context
            ),
            "graph_compiler": lambda context: self._compile_preview_candidate(
                data, context, model_config
            ),
            "graph_validator": lambda context: self._validate_graph_candidate(context),
        }
        supervisor = SpecToGraphSupervisor(
            model=model,
            callbacks=callbacks,
            request_state={
                "input_type": data.get("input_type") or "text",
                "model_config": {
                    "runtime_config_id": model_config.get("runtime_config_id", ""),
                    "display_name": model_config.get("display_name", ""),
                    "model": model_config.get("model", ""),
                },
            },
            stage_results=dict((checkpoint or {}).get("stage_results", {})),
            trace=list((checkpoint or {}).get("trace", [])),
            progress_callback=progress_callback,
        )
        outcome = supervisor.run()
        compiler_result = outcome["stage_results"].get("graph_compiler", {})
        validation_report = outcome["stage_results"].get(
            "graph_validator",
            self._empty_validation_report("DeepAgent 未完成 Graph Validator"),
        )
        if outcome["status"] == "paused":
            return {
                "can_generate": False,
                "status": "paused",
                "preflight": preflight,
                "spec": compiler_result.get("spec", {}),
                "mermaid": compiler_result.get("mermaid", ""),
                "node_summaries": compiler_result.get("node_summaries", []),
                "node_notes": compiler_result.get("node_notes", []),
                "change_summary": compiler_result.get("change_summary", []),
                "validation_report": validation_report,
                "orchestration": outcome["orchestration"],
            }
        return {
            **compiler_result,
            "status": outcome["status"],
            "validation_report": validation_report,
            "orchestration": outcome["orchestration"],
        }

    def create_preview_task(
        self, data: dict[str, Any], account: Account
    ) -> dict[str, Any]:
        """Create a durable preview task and dispatch it outside the request lifecycle."""
        preflight = self._run_preflight(data, account)
        status = "queued" if preflight["can_generate_graph"] else "waiting_for_user"
        task_model = cast(Any, SpecToGraphTask)
        task: Any = task_model(
            id=uuid7(),
            account_id=account.id,
            status=status,
            current_step="requirement",
            request_payload=data,
            checkpoint={"stage_results": {}, "trace": []},
            progress=self._build_task_progress("requirement", "pending", []),
            result={"preflight": preflight} if status == "waiting_for_user" else {},
        )
        with self.db.auto_commit():
            self.db.session.add(task)
        if status == "queued":
            self._dispatch_preview_task(task)
        return self._dump_preview_task(task)

    def get_preview_task(self, task_id: UUID, account: Account) -> dict[str, Any]:
        return self._dump_preview_task(self._get_preview_task(task_id, account))

    def resume_preview_task(self, task_id: UUID, account: Account) -> dict[str, Any]:
        task = self._get_preview_task(task_id, account)
        if task.status in {"completed", "needs_repair"}:
            return self._dump_preview_task(task)
        if task.status in {"queued", "running"} and not self._is_task_stale(task):
            return self._dump_preview_task(task)
        with self.db.auto_commit():
            task.status = "queued"
            task.error = ""
            task.finished_at = None
            task.updated_at = datetime.now()
        self._dispatch_preview_task(task)
        return self._dump_preview_task(task)

    def revise_preview_task(
        self, task_id: UUID, data: dict[str, Any], account: Account
    ) -> dict[str, Any]:
        """Apply a constrained natural-language structural revision to a completed preview."""
        task = self._get_preview_task(task_id, account)
        if task.status != "completed" or not isinstance(task.result, dict):
            raise ValidateErrorException("图预览尚未完成，不能修改")
        instruction = _clean_text(data.get("instruction"))
        if not instruction:
            raise ValidateErrorException("请描述要修改的流程结构")
        preview = dict(task.result)
        spec = (
            cast(dict[str, Any], preview.get("spec"))
            if isinstance(preview.get("spec"), dict)
            else {}
        )
        node_summaries = list(preview.get("node_summaries") or [])
        step_numbers = [
            int(value) for value in re.findall(r"第?\s*(\d+)\s*步?", instruction)
        ]
        if "并行" in instruction and len(step_numbers) >= 2:
            node_summaries = self._make_steps_parallel(node_summaries, step_numbers[:2])
            summary = f"已将步骤{step_numbers[0]}和步骤{step_numbers[1]}改为并行，并加入结果汇合节点。"
        elif "串行" in instruction and len(step_numbers) >= 2:
            node_summaries = self._build_node_summaries(spec)
            summary = f"已恢复串行顺序，步骤{step_numbers[0]}完成后再执行步骤{step_numbers[1]}。"
        else:
            raise ValidateErrorException(
                "当前可直接执行并行/串行结构调整；请明确写出步骤编号，例如“第2步和第3步并行”"
            )
        model_config = self._resolve_model_config(
            dict(task.request_payload or {}), account
        )
        preview["node_summaries"] = node_summaries
        preview["mermaid"] = self._build_mermaid(node_summaries)
        preview["draft_graph"] = self._build_draft_graph(node_summaries, model_config)
        preview["node_notes"] = [
            {
                "node_id": item["node_id"],
                "title": item["node_name"],
                "note": item["annotation"],
                "status": item["status"],
            }
            for item in node_summaries
            if item.get("annotation")
        ]
        preview["change_summary"] = [*preview.get("change_summary", []), summary]
        preview["revisions"] = [
            *preview.get("revisions", []),
            {
                "instruction": instruction,
                "summary": summary,
                "created_at": datetime.now().isoformat(),
            },
        ]
        validation = self._validate_graph_candidate(
            {"stage_results": {"graph_compiler": preview}}
        )
        if validation.get("blocking"):
            raise ValidateErrorException(
                "修改后的 Graph Validator 未通过，未保存本次修改"
            )
        preview["validation_report"] = validation
        with self.db.auto_commit():
            task.result = preview
            checkpoint = dict(task.checkpoint or {})
            stage_results = dict(checkpoint.get("stage_results", {}))
            stage_results["graph_compiler"] = preview
            stage_results["graph_validator"] = validation
            checkpoint["stage_results"] = stage_results
            task.checkpoint = checkpoint
            task.updated_at = datetime.now()
        return self._dump_preview_task(task)

    def regenerate_preview_node(
        self,
        task_id: UUID,
        node_id: str,
        data: dict[str, Any],
        account: Account,
    ) -> dict[str, Any]:
        """Regenerate one failed code node while preserving the rest of the graph."""
        task = self._get_preview_task(task_id, account)
        if task.status != "needs_repair" or not isinstance(task.result, dict):
            raise ValidateErrorException("当前图预览没有等待修复的代码节点")

        preview = dict(task.result)
        node_summaries = [
            dict(item)
            for item in preview.get("node_summaries", [])
            if isinstance(item, dict)
        ]
        target_index = next(
            (
                index
                for index, item in enumerate(node_summaries)
                if item.get("node_id") == node_id
            ),
            None,
        )
        if target_index is None:
            raise NotFoundException("待修复代码节点不存在")
        target = node_summaries[target_index]
        if (
            target.get("workflow_node_type") != "code"
            or target.get("status") != "failed"
        ):
            raise ValidateErrorException("只能重新生成 failed 状态的代码节点")

        spec = preview.get("spec") if isinstance(preview.get("spec"), dict) else {}
        regenerated_candidates = self._build_node_summaries(cast(dict[str, Any], spec))
        regenerated = next(
            (
                dict(item)
                for item in regenerated_candidates
                if item.get("node_id") == node_id
            ),
            None,
        )
        if regenerated is None or regenerated.get("workflow_node_type") != "code":
            raise ValidateErrorException("无法根据当前 Spec 重新生成目标代码节点")

        previous_regeneration: dict[str, Any] = (
            cast(dict[str, Any], target.get("regeneration"))
            if isinstance(target.get("regeneration"), dict)
            else {}
        )
        attempt_count = int(previous_regeneration.get("attempt_count") or 0) + 1
        history = list(previous_regeneration.get("history") or [])
        previous_implementation: dict[str, Any] = (
            cast(dict[str, Any], target.get("implementation"))
            if isinstance(target.get("implementation"), dict)
            else {}
        )
        selected_model: dict[str, Any] = (
            cast(dict[str, Any], data.get("model_config"))
            if isinstance(data.get("model_config"), dict)
            else {}
        )
        history.append(
            {
                "attempt": attempt_count,
                "model": {
                    "runtime_config_id": _clean_text(
                        selected_model.get("runtime_config_id")
                    ),
                    "model": _clean_text(selected_model.get("model")),
                },
                "errors": list(previous_implementation.get("errors") or []),
                "created_at": datetime.now().isoformat(),
            }
        )
        regenerated["regeneration"] = {
            "attempt_count": attempt_count,
            "suggest_model_switch": regenerated.get("status") == "failed"
            and attempt_count >= 2,
            "history": history,
        }
        node_summaries[target_index] = regenerated
        preview["node_summaries"] = node_summaries
        preview["mermaid"] = self._build_mermaid(node_summaries)
        self._patch_draft_code_node(preview, regenerated)
        preview["node_notes"] = [
            {
                "node_id": item["node_id"],
                "title": item["node_name"],
                "note": item["annotation"],
                "status": item["status"],
            }
            for item in node_summaries
            if item.get("annotation")
        ]
        preview["change_summary"] = [
            *preview.get("change_summary", []),
            f"已重新生成 {target.get('node_name') or node_id}；其他节点与连线保持不变。",
        ]

        validation = self._validate_graph_candidate(
            {"stage_results": {"graph_compiler": preview}}
        )
        if validation.get("blocking"):
            raise ValidateErrorException("重新生成后出现结构性校验错误，未保存本次结果")
        preview_status = "completed" if validation.get("runnable") else "needs_repair"
        preview["status"] = preview_status
        preview["validation_report"] = validation
        preview["can_generate"] = True
        orchestration = dict(preview.get("orchestration") or {})
        execution_plan = dict(orchestration.get("execution_plan") or {})
        execution_plan.update(
            {
                "current_step": ""
                if preview_status == "completed"
                else "repair_failed_nodes",
                "next_step": ""
                if preview_status == "completed"
                else "repair_failed_nodes",
                "blocking_reason": ""
                if preview_status == "completed"
                else validation.get("summary", ""),
            }
        )
        orchestration.update(
            {"status": preview_status, "execution_plan": execution_plan}
        )
        preview["orchestration"] = orchestration

        with self.db.auto_commit():
            task.status = preview_status
            task.current_step = execution_plan["current_step"]
            task.result = preview
            checkpoint = dict(task.checkpoint or {})
            stage_results = dict(checkpoint.get("stage_results") or {})
            stage_results["graph_compiler"] = preview
            stage_results["graph_validator"] = validation
            checkpoint["stage_results"] = stage_results
            task.checkpoint = checkpoint
            task.progress = self._progress_from_preview(preview)
            task.error = ""
            task.finished_at = datetime.now()
            task.updated_at = datetime.now()
        return self._dump_preview_task(task)

    @staticmethod
    def _patch_draft_code_node(
        preview: dict[str, Any], summary: dict[str, Any]
    ) -> None:
        draft_graph: dict[str, Any] = (
            cast(dict[str, Any], preview.get("draft_graph"))
            if isinstance(preview.get("draft_graph"), dict)
            else {}
        )
        draft_nodes: list[dict[str, Any]] = (
            cast(list[dict[str, Any]], draft_graph.get("nodes"))
            if isinstance(draft_graph.get("nodes"), list)
            else []
        )
        draft_node = next(
            (
                item
                for item in draft_nodes
                if item.get("source_node_id") == summary.get("node_id")
            ),
            None,
        )
        if draft_node is None:
            raise ValidateErrorException(
                "预览缺少目标节点的稳定 draft_graph 映射，请重新生成整张图"
            )
        implementation: dict[str, Any] = (
            cast(dict[str, Any], summary.get("implementation"))
            if isinstance(summary.get("implementation"), dict)
            else {}
        )
        draft_node.update(
            {
                "title": _clean_text(summary.get("node_name"))[:50],
                "description": _clean_text(
                    summary.get("annotation") or summary.get("responsibility")
                ),
                "implementation_status": summary.get("status", "generated"),
                "code": implementation.get("code", ""),
                "dependencies": implementation.get("dependencies", []),
                "implementation_errors": implementation.get("errors", []),
                "regeneration": summary.get("regeneration", {}),
            }
        )

    def _make_steps_parallel(
        self,
        node_summaries: list[dict[str, Any]],
        step_numbers: list[int],
    ) -> list[dict[str, Any]]:
        first_id, second_id = [f"n_{number}" for number in sorted(step_numbers)]
        node_by_id = {
            item["node_id"]: {
                **item,
                "upstream": list(item.get("upstream", [])),
                "downstream": list(item.get("downstream", [])),
            }
            for item in node_summaries
        }
        if first_id not in node_by_id or second_id not in node_by_id:
            raise ValidateErrorException("指定的步骤编号不存在")
        first = node_by_id[first_id]
        second = node_by_id[second_id]
        common_upstream = first.get("upstream", [""])[0]
        if not common_upstream:
            raise ValidateErrorException("开始节点不能直接参与该并行修改")
        following = next(
            (value for value in second.get("downstream", []) if value != first_id),
            "n_end",
        )
        upstream_node = node_by_id[common_upstream]
        upstream_node["downstream"] = [
            value
            for value in upstream_node["downstream"]
            if value not in {first_id, second_id}
        ]
        upstream_node["downstream"].extend([first_id, second_id])
        join_id = f"n_join_{step_numbers[0]}_{step_numbers[1]}"
        first["upstream"] = [common_upstream]
        second["upstream"] = [common_upstream]
        first["downstream"] = [join_id]
        second["downstream"] = [join_id]
        join_inputs = [f"branch_{step_numbers[0]}", f"branch_{step_numbers[1]}"]
        join = {
            "node_id": join_id,
            "node_name": f"汇合：步骤{step_numbers[0]}和步骤{step_numbers[1]}",
            "node_type": "code",
            "workflow_node_type": "code",
            "responsibility": "汇合两个并行分支的真实输出并传递给下游。",
            "inputs": join_inputs,
            "outputs": ["output"],
            "upstream": [first_id, second_id],
            "downstream": [following],
            "status": "generated",
            "todo": [],
            "annotation": "使用完整代码汇合并行分支，不丢失任一分支结果。",
            "implementation": {
                **code_implementation(
                    passthrough_join_code(join_inputs), output_type="object"
                ),
                "input_names": join_inputs,
            },
        }
        if following in node_by_id:
            node_by_id[following]["upstream"] = [
                join_id if value in {first_id, second_id} else value
                for value in node_by_id[following]["upstream"]
            ]
            if join_id not in node_by_id[following]["upstream"]:
                node_by_id[following]["upstream"].append(join_id)
        result = []
        for item in node_summaries:
            if item["node_id"] == following:
                result.append(join)
            result.append(node_by_id[item["node_id"]])
        return result

    def execute_preview_task(self, task_id: UUID) -> None:
        """Execute or resume from the last completed functional-subagent checkpoint."""
        with self.db.auto_commit():
            task: Any = (
                self.db.session.query(SpecToGraphTask)
                .filter(
                    SpecToGraphTask.id == task_id,
                )
                .with_for_update()
                .one_or_none()
            )
            if task is None or task.status in {"completed", "needs_repair"}:
                return
            if task.status == "running" and not self._is_task_stale(task):
                return
            restored_trace = list((task.checkpoint or {}).get("trace", []))
            restored_completed = [item["stage"] for item in restored_trace]
            restored_current = next(
                (item for item in STAGE_ORDER if item not in restored_completed), ""
            )
            task.status = "running"
            task.current_step = restored_current
            task.progress = self._build_task_progress(
                restored_current, "running", restored_completed
            )
            task.attempt_count = int(task.attempt_count or 0) + 1
            task.started_at = task.started_at or datetime.now()
            task.finished_at = None
            task.error = ""
            task.updated_at = datetime.now()

        account = (
            self.db.session.query(Account)
            .filter(Account.id == task.account_id)
            .one_or_none()
        )
        if account is None:
            self._fail_preview_task(task, "任务所属用户不存在")
            return

        def persist_progress(
            stage: str, status: str, checkpoint: dict[str, Any]
        ) -> None:
            completed = [item["stage"] for item in checkpoint.get("trace", [])]
            next_step = next(
                (item for item in STAGE_ORDER if item not in completed), ""
            )
            with self.db.auto_commit():
                task.status = "running"
                task.current_step = stage if status == "running" else next_step
                task.checkpoint = checkpoint
                task.progress = self._build_task_progress(stage, status, completed)
                task.updated_at = datetime.now()

        try:
            preview = self.build_preview(
                dict(task.request_payload or {}),
                account,
                checkpoint=dict(task.checkpoint or {}),
                progress_callback=persist_progress,
            )
            preview_status = _clean_text(preview.get("status"))
            final_status = (
                preview_status
                if preview_status in {"completed", "needs_repair"}
                else "paused"
            )
            with self.db.auto_commit():
                task.status = final_status
                task.current_step = (
                    ""
                    if final_status == "completed"
                    else (
                        preview.get("orchestration", {})
                        .get("execution_plan", {})
                        .get("current_step", "")
                    )
                )
                task.result = preview
                task.progress = self._progress_from_preview(preview)
                task.error = (
                    ""
                    if final_status in {"completed", "needs_repair"}
                    else (
                        preview.get("orchestration", {})
                        .get("execution_plan", {})
                        .get("blocking_reason", "")
                    )
                )
                task.finished_at = (
                    datetime.now()
                    if final_status in {"completed", "needs_repair"}
                    else None
                )
                task.updated_at = datetime.now()
        except Exception as exc:  # noqa: BLE001 - durable task boundary
            self._fail_preview_task(task, str(exc))

    def _dispatch_preview_task(self, task: Any) -> None:
        try:
            self.task_dispatcher.dispatch(
                run_spec_to_graph_preview,
                run_spec_to_graph_preview_task,
                str(task.id),
            )
        except Exception as exc:  # noqa: BLE001 - normalize queue failures into resumable state
            self._fail_preview_task(task, f"后台任务派发失败：{exc}")

    def _get_preview_task(self, task_id: UUID, account: Account) -> Any:
        task: Any = (
            self.db.session.query(SpecToGraphTask)
            .filter(SpecToGraphTask.id == task_id)
            .one_or_none()
        )
        if task is None:
            raise NotFoundException("图预览任务不存在")
        if task.account_id != account.id:
            raise ForbiddenException("无权访问该图预览任务")
        return task

    def _fail_preview_task(self, task: Any, message: str) -> None:
        with self.db.auto_commit():
            task.status = "paused"
            task.error = _clean_text(message)[:2000] or "任务执行失败"
            task.finished_at = None
            task.updated_at = datetime.now()

    def _is_task_stale(self, task: Any) -> bool:
        return (
            task.status == "running"
            and task.updated_at < datetime.now() - self.TASK_STALE_AFTER
        )

    def _dump_preview_task(self, task: Any) -> dict[str, Any]:
        stale = self._is_task_stale(task)
        status = "interrupted" if stale else task.status
        return {
            "task_id": str(task.id),
            "status": status,
            "current_step": task.current_step,
            "progress": task.progress or {},
            "result": task.result or {},
            "error": task.error,
            "attempt_count": task.attempt_count,
            "can_resume": status in {"paused", "interrupted"},
            "can_regenerate_failed_nodes": status == "needs_repair",
            "request": task.request_payload or {},
            "created_at": datetime_to_timestamp(task.created_at),
            "updated_at": datetime_to_timestamp(task.updated_at),
        }

    @staticmethod
    def _build_task_progress(
        current_stage: str, current_status: str, completed: list[str]
    ) -> dict[str, Any]:
        steps = []
        for stage in STAGE_ORDER:
            if stage in completed:
                status = "completed"
            elif stage == current_stage:
                status = current_status
            else:
                status = "pending"
            steps.append(
                {
                    "stage": stage,
                    "subagent": STAGE_AGENT_NAMES[stage],
                    "status": status,
                }
            )
        if current_stage == "repair_failed_nodes":
            steps.append(
                {
                    "stage": "repair_failed_nodes",
                    "subagent": "CodeImplementationSubAgent",
                    "status": current_status,
                }
            )
        completed_count = len([item for item in steps if item["status"] == "completed"])
        return {
            "steps": steps,
            "completed_count": completed_count,
            "total_count": len(steps),
        }

    def _progress_from_preview(self, preview: dict[str, Any]) -> dict[str, Any]:
        trace = preview.get("orchestration", {}).get("trace", [])
        completed = [
            item.get("stage") for item in trace if item.get("status") == "completed"
        ]
        current = (
            preview.get("orchestration", {})
            .get("execution_plan", {})
            .get("current_step", "")
        )
        current_status = (
            "needs_repair"
            if preview.get("status") == "needs_repair"
            else ("paused" if current else "completed")
        )
        return self._build_task_progress(current, current_status, completed)

    def _compile_preview_candidate(
        self,
        data: dict[str, Any],
        context: dict[str, Any],
        model_config: dict[str, Any],
    ) -> dict[str, Any]:
        stage_results = context["stage_results"]
        preflight = stage_results["requirement"]
        capability_stage = stage_results["capability"]
        source_text = _clean_text(data.get("source_text"))
        supplement_text = _clean_text(data.get("supplement_text"))
        recognized = preflight["recognized"]
        spec = {
            "goal": recognized["goal"],
            "input_source": recognized["input_source"],
            "expected_output": recognized["expected_output"],
            "key_steps": recognized["key_steps"],
            "constraints": self._extract_constraints(source_text, supplement_text),
            "input_type": data.get("input_type") or "text",
            "capability_plan": capability_stage.get("capability_plan", {}),
            "execution_details": {
                **preflight.get("resolved_execution_details", {}),
                **_conversation_answer_map(data.get("conversation")),
            },
        }
        node_summaries = self._build_node_summaries(spec)
        mermaid = self._build_mermaid(node_summaries)
        draft_graph = self._build_draft_graph(node_summaries, model_config)
        node_notes = [
            {
                "node_id": item["node_id"],
                "title": item["node_name"],
                "note": item["annotation"],
                "status": item["status"],
            }
            for item in node_summaries
            if item.get("annotation")
        ]
        return {
            "can_generate": True,
            "preflight": preflight,
            "spec": spec,
            "mermaid": mermaid,
            "node_summaries": node_summaries,
            "node_notes": node_notes,
            "draft_graph": draft_graph,
            "change_summary": [PREVIEW_CHANGE_SUMMARY],
            "tool_resolution": capability_stage.get("tool_resolution", {}),
            "tool_or_code_spec": capability_stage.get("tool_or_code_spec", []),
            "debug_plan": capability_stage.get("debug_plan", []),
            "summary": "结构化 Graph Candidate 编译完成",
        }

    def confirm_preview(self, data: dict[str, Any], account: Account) -> dict[str, Any]:
        if data.get("graph_confirmed") is not True:
            raise ValidateErrorException(
                "请再次确认流程图；生成工作流后需要进入画布形成新版本才能修改"
            )
        preview = data.get("preview")
        preview_task_id = data.get("preview_task_id")
        if preview_task_id:
            try:
                preview_task = self._get_preview_task(
                    UUID(str(preview_task_id)), account
                )
            except (TypeError, ValueError):
                raise ValidateErrorException("图预览任务 ID 无效") from None
            if preview_task.status != "completed":
                if preview_task.status == "needs_repair":
                    raise ValidateErrorException(
                        "仍有失败代码节点，请修复并重新验证后再创建可运行工作流"
                    )
                raise ValidateErrorException("图预览任务尚未完成")
            preview = preview_task.result
        if not isinstance(preview, dict):
            preview = self.build_preview(data, account)
        if not preview.get("can_generate"):
            raise ValidateErrorException("核心信息缺失，不能创建工作流草稿")
        validation_report = self._validate_graph_candidate(
            {
                "stage_results": {"graph_compiler": preview},
            }
        )
        if validation_report.get("blocking") or not validation_report.get("runnable"):
            raise ValidateErrorException("Graph Validator 未通过，不能创建工作流草稿")
        preview["validation_report"] = validation_report

        name = (
            _clean_text(data.get("name"))
            or preview.get("spec", {}).get("goal")
            or "AgentOS 工作流草稿"
        )
        description = (
            _clean_text(data.get("description"))
            or f"由 AgentOS Spec-to-Graph 生成：{preview.get('spec', {}).get('goal', '')}"
        )
        draft_graph = preview.get("draft_graph")
        if not isinstance(draft_graph, dict) or not draft_graph.get("nodes"):
            raise ValidateErrorException(
                "预览中缺少已校验的可执行 draft_graph，请重新生成图预览"
            )
        tool_call_name = self._unique_tool_call_name(name, account)

        asset_id = uuid7()
        version_id = uuid7()
        workflow_id = uuid7()
        source_text = _clean_text(data.get("source_text"))
        supplement_text = _clean_text(data.get("supplement_text"))
        snapshot = {
            "source_text": source_text,
            "supplement_text": supplement_text,
            "preflight": preview.get("preflight", {}),
            "source_type": data.get("input_type") or "text",
            "entrypoint": _clean_text(data.get("entrypoint")) or "direct_preview",
            "sop_session_id": _clean_text(data.get("sop_session_id")),
            "sop_preview_task_id": _clean_text(data.get("sop_preview_task_id")),
            "conversation": _normalize_conversation(data.get("conversation")),
            "conversation_memory": _build_conversation_memory(data.get("conversation")),
            "conversation_asset_summary": CONVERSATION_ASSET_SUMMARY,
            "execution_plan": preview.get("orchestration", {}).get(
                "execution_plan", {}
            ),
            "subagent_trace": preview.get("orchestration", {}).get("trace", []),
            "requirement_state": preview.get("preflight", {}).get("recognized", {}),
            "capability_plan": preview.get("spec", {}).get("capability_plan", {}),
            "tool_resolution": preview.get("tool_resolution", {}),
            "tool_or_code_spec": preview.get("tool_or_code_spec", []),
            "debug_plan": preview.get("debug_plan", []),
            "graph_candidate": {
                "node_summaries": preview.get("node_summaries", []),
                "mermaid": preview.get("mermaid", ""),
            },
            "validation_report": validation_report,
            "graph_confirmed": True,
            "revisions": preview.get("revisions", []),
        }

        workflow = Workflow(
            id=workflow_id,
            account_id=account.id,
            name=name[:50],
            tool_call_name=tool_call_name,
            icon=data.get("icon") or WORKFLOW_ICON,
            description=description[:1024],
            graph=DEFAULT_WORKFLOW_CONFIG["graph"],
            draft_graph=draft_graph,
            is_debug_passed=False,
            status=WorkflowStatus.DRAFT,
        )
        asset = SolutionAsset(
            id=asset_id,
            account_id=account.id,
            workflow_id=workflow_id,
            current_version_id=version_id,
            name=name[:255],
            asset_type="workflow",
            source_type=data.get("input_type") or "text",
            status="draft",
            description=description,
            asset_metadata={
                "hard_gates": HARD_GATE_FIELDS,
                "mvp": "spec_to_graph",
                "compiler_chain": SPEC_TO_GRAPH_LONG_CHAIN_PROMPTS,
                "orchestrator": "deepagents.create_deep_agent",
                "functional_subagents": [
                    "RequirementSubAgent",
                    "CapabilitySubAgent",
                    "ExecutionDetailSubAgent",
                    "GraphCompilerSubAgent",
                    "GraphValidatorSubAgent",
                ],
                "conversation_asset": True,
                "entrypoint": _clean_text(data.get("entrypoint")) or "direct_preview",
                "sop_session_id": _clean_text(data.get("sop_session_id")),
                "sop_preview_task_id": _clean_text(data.get("sop_preview_task_id")),
                "memory": {
                    "enabled": True,
                    "type": "request_conversation_memory",
                    "upgrade_path": "dependents",
                    "contract": MEMORY_PROMPT_CONTRACT,
                },
            },
        )
        version = SolutionAssetVersion(
            id=version_id,
            asset_id=asset_id,
            account_id=account.id,
            workflow_id=workflow_id,
            version_number=1,
            source_text=source_text,
            supplement_text=supplement_text,
            spec=preview["spec"],
            mermaid=preview["mermaid"],
            node_summaries=preview["node_summaries"],
            node_notes=preview.get("node_notes", []),
            change_summary=preview.get("change_summary", []),
            draft_graph=draft_graph,
            generation_source="spec_to_graph",
            snapshot=snapshot,
        )
        graph_version = WorkflowGraphVersion(
            account_id=account.id,
            workflow_id=workflow_id,
            version_number=1,
            source="spec_to_graph",
            commit_message="Spec-to-Graph 初始生成",
            change_summary=preview.get("change_summary", []),
            diff={
                "added_nodes": draft_graph.get("nodes", []),
                "deleted_nodes": [],
                "updated_nodes": [],
                "added_edges": draft_graph.get("edges", []),
                "deleted_edges": [],
                "updated_edges": [],
            },
            graph=draft_graph,
            tags=[],
            related_context={
                "solution_asset_id": str(asset_id),
                "solution_asset_version_id": str(version_id),
                "entrypoint": _clean_text(data.get("entrypoint")) or "direct_preview",
                "sop_session_id": _clean_text(data.get("sop_session_id")),
            },
            created_by=account.id,
        )
        with self.db.auto_commit():
            self.db.session.add(workflow)
            self.db.session.add(asset)
            self.db.session.add(version)
            self.db.session.add(graph_version)

        return {
            "workflow_id": str(workflow_id),
            "asset_id": str(asset_id),
            "version_id": str(version_id),
            "version_number": 1,
            "draft_graph": draft_graph,
            "asset": self._dump_asset(asset, version),
        }

    def get_asset(self, asset_id: Any, account: Account) -> dict[str, Any]:
        asset = (
            self.db.session.query(SolutionAsset)
            .filter(SolutionAsset.id == asset_id)
            .one_or_none()
        )
        if not asset:
            raise NotFoundException("解决方案资产不存在")
        if asset.account_id != account.id:
            raise ForbiddenException("无权限访问该解决方案资产")
        version = None
        if asset.current_version_id:
            version = (
                self.db.session.query(SolutionAssetVersion)
                .filter(
                    SolutionAssetVersion.id == asset.current_version_id,
                    SolutionAssetVersion.account_id == account.id,
                )
                .one_or_none()
            )
        return self._dump_asset(asset, version)

    def get_asset_versions(self, asset_id: Any, account: Account) -> list[dict[str, Any]]:
        """List durable milestones for one solution asset, newest first."""
        asset = (
            self.db.session.query(SolutionAsset)
            .filter(SolutionAsset.id == asset_id)
            .one_or_none()
        )
        if not asset:
            raise NotFoundException("解决方案资产不存在")
        if asset.account_id != account.id:
            raise ForbiddenException("无权限访问该解决方案资产")
        versions = (
            self.db.session.query(SolutionAssetVersion)
            .filter(
                SolutionAssetVersion.asset_id == asset.id,
                SolutionAssetVersion.account_id == account.id,
            )
            .order_by(SolutionAssetVersion.version_number.desc())
            .all()
        )
        return [self._dump_version(version) for version in versions]

    def get_workflow_asset(self, workflow_id: Any, account: Account) -> dict[str, Any]:
        asset = (
            self.db.session.query(SolutionAsset)
            .filter(
                SolutionAsset.workflow_id == workflow_id,
                SolutionAsset.account_id == account.id,
            )
            .order_by(SolutionAsset.created_at.desc())
            .first()
        )
        if not asset:
            raise NotFoundException("该工作流未关联解决方案资产")
        return self.get_asset(asset.id, account)

    def get_assets_with_page(
        self,
        req: PaginatorReq,
        account: Account,
        search_word: str = "",
        status: str = "",
    ) -> tuple[list[dict[str, Any]], Paginator]:
        paginator = Paginator(db=self.db, req=req)
        filters = [SolutionAsset.account_id == account.id]
        if search_word:
            filters.append(SolutionAsset.name.ilike(f"%{search_word}%"))
        if status:
            filters.append(SolutionAsset.status == status)

        assets = paginator.paginate(
            self.db.session.query(SolutionAsset)
            .filter(*filters)
            .order_by(desc("created_at"))
        )
        versions = self._get_current_versions(assets, account)
        return [
            self._dump_asset(asset, versions.get(str(asset.current_version_id)))
            for asset in assets
        ], paginator

    def _build_preflight_orchestration(
        self, preflight: dict[str, Any]
    ) -> dict[str, Any]:
        blocked = not bool(preflight.get("can_generate_graph"))
        blocked_stage = (
            "requirement"
            if preflight.get("hard_missing_fields")
            else "execution_detail"
        )
        requirement_runtime = preflight.get("requirement_runtime", {})
        return {
            "runtime": requirement_runtime.get("runtime")
            or "deterministic_preflight_fallback",
            "supervisor": "SpecToGraphDeepAgentSupervisor",
            "status": "waiting_for_user" if blocked else "ready",
            "execution_plan": {
                "steps": [
                    {"stage": "requirement", "subagent": "RequirementSubAgent"},
                    {"stage": "capability", "subagent": "CapabilitySubAgent"},
                    {
                        "stage": "execution_detail",
                        "subagent": "ExecutionDetailSubAgent",
                    },
                    {"stage": "graph_compiler", "subagent": "GraphCompilerSubAgent"},
                    {"stage": "graph_validator", "subagent": "GraphValidatorSubAgent"},
                ],
                "completed_steps": ["requirement"],
                "current_step": blocked_stage if blocked else "capability",
                "next_step": blocked_stage if blocked else "capability",
                "blocking_reason": (
                    preflight.get("missing_summary", "信息尚未确认完整")
                    if blocked
                    else ""
                ),
            },
            "trace": [
                {
                    "stage": blocked_stage,
                    "subagent": STAGE_AGENT_NAMES[blocked_stage],
                    "status": "waiting_for_user" if blocked else "completed",
                }
            ],
            "retry_count": 0,
            "errors": [],
        }

    def _build_paused_preview(
        self, preflight: dict[str, Any], reason: str
    ) -> dict[str, Any]:
        return {
            "can_generate": False,
            "status": "paused",
            "preflight": preflight,
            "spec": {},
            "mermaid": "",
            "node_summaries": [],
            "node_notes": [],
            "change_summary": [],
            "validation_report": self._empty_validation_report(
                "DeepAgent 尚未执行 Graph Validator"
            ),
            "orchestration": {
                **self._build_preflight_orchestration(preflight),
                "status": "paused",
                "execution_plan": {
                    **self._build_preflight_orchestration(preflight)["execution_plan"],
                    "current_step": "capability",
                    "next_step": "capability",
                    "blocking_reason": reason,
                },
                "errors": [
                    {"attempt": 0, "type": "ModelConfigurationError", "message": reason}
                ],
            },
        }

    def _build_capability_stage(self, context: dict[str, Any]) -> dict[str, Any]:
        preflight = context["stage_results"]["requirement"]
        capability_plan = preflight.get("capability_plan", {})
        capabilities = capability_plan.get("required_capabilities", [])
        tool_or_code_spec = []
        debug_plan = []
        for item in capabilities if isinstance(capabilities, list) else []:
            if not isinstance(item, dict):
                continue
            capability_id = _clean_text(item.get("capability_id"))
            label = _clean_text(item.get("label")) or "执行能力"
            tool_or_code_spec.append(
                {
                    "capability_id": capability_id,
                    "name": label,
                    "reason": _clean_text(item.get("reason")),
                    "expected_input": "上游节点的结构化输出",
                    "expected_output": f"{label}的结构化执行结果",
                    "runtime": "code_node",
                    "dependencies": ["python-docx"] if "word" in capability_id else [],
                    "status": "implemented",
                }
            )
            debug_plan.append(
                {
                    "capability_id": capability_id,
                    "fixture": "使用一个最小有效输入样例",
                    "assertion": "代码通过 AST 校验，输出存在、结构可解析且错误不会被静默吞掉",
                }
            )
        return {
            "capability_plan": capability_plan,
            "tool_resolution": {
                "matched": capability_plan.get("available_tools", []),
                "missing": [],
                "status": "implemented",
            },
            "tool_or_code_spec": tool_or_code_spec,
            "debug_plan": debug_plan,
            "summary": f"能力规划完成，已准备 {len(tool_or_code_spec)} 个真实实现",
        }

    def _build_execution_detail_stage(self, context: dict[str, Any]) -> dict[str, Any]:
        preflight = context["stage_results"]["requirement"]
        missing_fields = preflight.get("execution_missing_fields", [])
        questions = self._build_preflight_questions(
            missing_fields, preflight.get("agent_questions")
        )
        return {
            "missing_fields": missing_fields,
            "questions": questions,
            "status": "needs_input" if missing_fields else "complete",
            "blocking_graph_preview": bool(missing_fields),
            "summary": (
                f"仍有 {len(missing_fields)} 个执行参数未确认，暂停图生成"
                if missing_fields
                else "执行参数已足够生成候选图"
            ),
        }

    def _validate_graph_candidate(self, context: dict[str, Any]) -> dict[str, Any]:
        compiler = context["stage_results"].get("graph_compiler", {})
        spec = compiler.get("spec", {})
        nodes = compiler.get("node_summaries", [])
        rules: list[dict[str, Any]] = []

        def add_rule(
            rule_id: str,
            passed: bool,
            message: str,
            suggestion: str,
            node_ids: list[str] | None = None,
            *,
            blocking: bool | None = None,
            repairable: bool = False,
        ) -> None:
            rules.append(
                {
                    "rule_id": rule_id,
                    "severity": "info" if passed else "error",
                    "passed": passed,
                    "node_ids": node_ids or [],
                    "message": message,
                    "suggestion": "" if passed else suggestion,
                    "blocking": (not passed) if blocking is None else blocking,
                    "repairable": repairable,
                }
            )

        recognized = compiler.get("preflight", {}).get("recognized", {})
        missing_core = [
            field for field in HARD_GATE_FIELDS if not recognized.get(field)
        ]
        add_rule(
            "STG-VAL-001",
            not missing_core,
            "核心字段完整"
            if not missing_core
            else f"核心字段缺失：{', '.join(missing_core)}",
            "返回 RequirementSubAgent 补问缺失字段",
        )

        node_ids = [
            str(item.get("node_id", "")) for item in nodes if isinstance(item, dict)
        ]
        unique_ids = (
            bool(node_ids) and len(node_ids) == len(set(node_ids)) and all(node_ids)
        )
        add_rule(
            "STG-VAL-002",
            unique_ids,
            "节点 ID 唯一且非空" if unique_ids else "节点 ID 缺失或重复",
            "由 GraphCompilerSubAgent 重新生成稳定节点 ID",
        )

        node_by_id = {
            str(item.get("node_id")): item for item in nodes if isinstance(item, dict)
        }
        has_boundary = any(
            item.get("workflow_node_type") == "start" for item in nodes
        ) and any(item.get("workflow_node_type") == "end" for item in nodes)
        add_rule(
            "STG-VAL-003",
            has_boundary,
            "候选图包含开始和结束节点" if has_boundary else "候选图缺少开始或结束节点",
            "补齐图边界节点",
        )

        broken_nodes = []
        for item in nodes:
            if not isinstance(item, dict):
                continue
            node_id = str(item.get("node_id", ""))
            refs = [*item.get("upstream", []), *item.get("downstream", [])]
            node_type = item.get("workflow_node_type")
            has_io = (
                node_type in {"question_classifier", "ifelse"}
                and bool(item.get("inputs"))
            ) or (
                bool(item.get("outputs"))
                and (node_type == "start" or bool(item.get("inputs")))
            )
            if not has_io or any(str(ref) not in node_by_id for ref in refs):
                broken_nodes.append(node_id)
        add_rule(
            "STG-VAL-004",
            not broken_nodes,
            "节点输入输出与上下游引用闭合"
            if not broken_nodes
            else "存在输入输出或连线不闭合的节点",
            "修复节点输入输出或上下游引用",
            broken_nodes,
        )

        invalid_implementations = []
        failed_code_nodes = []
        for item in nodes:
            if not isinstance(item, dict) or item.get("workflow_node_type") in {
                "start",
                "end",
                "llm",
            }:
                continue
            raw_implementation = item.get("implementation")
            implementation: dict[str, Any] = (
                cast(dict[str, Any], raw_implementation)
                if isinstance(raw_implementation, dict)
                else {}
            )
            node_type = item.get("workflow_node_type")
            invalid = bool(item.get("todo")) or str(item.get("status", "")).startswith(
                "needs_"
            )
            if node_type == "code":
                if (
                    item.get("status") == "failed"
                    or implementation.get("status") == "failed"
                ):
                    failed_code_nodes.append(str(item.get("node_id", "")))
                    invalid = False
                else:
                    invalid = invalid or bool(
                        validate_code_implementation(
                            _clean_text(implementation.get("code"))
                        )
                    )
            elif node_type == "tool":
                invalid = invalid or not all(
                    implementation.get(key)
                    for key in ("type", "provider_id", "tool_id")
                )
            elif node_type == "dataset_retrieval":
                invalid = invalid or not bool(implementation.get("dataset_ids"))
            elif node_type == "parameter_extractor":
                invalid = invalid or not isinstance(implementation.get("parameters"), list) or not implementation.get("parameters")
            elif node_type == "variable_assigner":
                invalid = invalid or not isinstance(implementation.get("assignments"), list) or not implementation.get("assignments")
            elif node_type in {"loop_container", "iteration_container"}:
                body_steps = implementation.get("body_steps")
                invalid = invalid or not isinstance(body_steps, list) or not body_steps
                if isinstance(body_steps, list):
                    for step in body_steps:
                        if not isinstance(step, dict):
                            invalid = True
                            continue
                        if step.get("type") == "llm":
                            invalid = invalid or not _clean_text(
                                step.get("prompt") or step.get("instruction")
                            )
                        else:
                            invalid = invalid or bool(
                                validate_code_implementation(
                                    _clean_text(step.get("code"))
                                )
                            )
            elif node_type == "human_in_loop":
                invalid = invalid or not _clean_text(implementation.get("prompt"))
            if invalid:
                invalid_implementations.append(str(item.get("node_id", "")))
        add_rule(
            "STG-VAL-005",
            not invalid_implementations,
            "所有执行节点均有真实实现或绑定"
            if not invalid_implementations
            else "存在占位代码、空工具或空知识库绑定",
            "返回能力规划或执行细节访谈，补齐真实实现后重新编译",
            invalid_implementations,
        )
        add_rule(
            "STG-VAL-009",
            not failed_code_nodes,
            "代码节点实现均已通过"
            if not failed_code_nodes
            else "存在生成或测试失败的代码节点",
            "只重新生成失败代码节点；连续失败时可切换更强模型",
            failed_code_nodes,
            blocking=False,
            repairable=bool(failed_code_nodes),
        )

        business_nodes = [
            item
            for item in nodes
            if isinstance(item, dict)
            and item.get("workflow_node_type") not in {"start", "end"}
        ]
        not_monolith = len(spec.get("key_steps", [])) < 2 or len(business_nodes) >= 2
        add_rule(
            "STG-VAL-006",
            not_monolith,
            "复杂任务未退化为单一大节点"
            if not_monolith
            else "复杂任务退化为单一大节点",
            "按关键步骤拆分职责和数据边界",
        )

        asset_complete = all(
            [
                compiler.get("preflight"),
                compiler.get("spec"),
                compiler.get("mermaid"),
                compiler.get("node_summaries"),
            ]
        )
        add_rule(
            "STG-VAL-007",
            bool(asset_complete),
            "预览资产字段完整" if asset_complete else "预览资产字段不完整",
            "补齐需求、Spec、Mermaid 和节点摘要",
        )

        draft_graph = compiler.get("draft_graph", {})
        draft_nodes = (
            draft_graph.get("nodes", []) if isinstance(draft_graph, dict) else []
        )
        invalid_draft_nodes = []
        for item in draft_nodes if isinstance(draft_nodes, list) else []:
            node_type = item.get("node_type")
            if node_type == "code" and item.get("implementation_status") == "failed":
                continue
            if node_type == "code" and validate_code_implementation(
                _clean_text(item.get("code"))
            ):
                invalid_draft_nodes.append(_clean_text(item.get("id")))
            elif node_type == "tool" and not all(
                item.get(key) for key in ("type", "provider_id", "tool_id")
            ):
                invalid_draft_nodes.append(_clean_text(item.get("id")))
            elif node_type == "dataset_retrieval" and not item.get("dataset_ids"):
                invalid_draft_nodes.append(_clean_text(item.get("id")))
            elif node_type == "parameter_extractor" and not item.get("parameters"):
                invalid_draft_nodes.append(_clean_text(item.get("id")))
            elif node_type == "variable_assigner" and not item.get("assignments"):
                invalid_draft_nodes.append(_clean_text(item.get("id")))
        # Local loop/iteration canvases are persisted as child workflow nodes.
        # Therefore a valid DSL can legitimately contain more draft nodes than
        # the Graph Preview summary: compare the root-node source mapping and
        # verify that every container owns at least one local child instead of
        # requiring the two raw list lengths to be identical.
        draft_roots = [
            item
            for item in draft_nodes
            if isinstance(item, dict) and not _clean_text(item.get("parent_id"))
        ]
        expected_source_ids = {
            _clean_text(item.get("node_id"))
            for item in nodes
            if isinstance(item, dict)
        }
        actual_source_ids = {
            _clean_text(item.get("source_node_id"))
            for item in draft_roots
            if _clean_text(item.get("source_node_id"))
        }
        container_root_ids = {
            _clean_text(item.get("id"))
            for item in draft_roots
            if item.get("node_type") in {"loop_container", "iteration_container"}
        }
        child_parent_ids = {
            _clean_text(item.get("parent_id"))
            for item in draft_nodes
            if isinstance(item, dict) and _clean_text(item.get("parent_id"))
        }
        exact_graph_valid = (
            bool(draft_nodes)
            and len(draft_roots) == len(nodes)
            and actual_source_ids == expected_source_ids
            and container_root_ids.issubset(child_parent_ids)
            and not invalid_draft_nodes
        )
        add_rule(
            "STG-VAL-008",
            exact_graph_valid,
            "待资产化 draft_graph 与候选节点一致且可执行"
            if exact_graph_valid
            else "待资产化 draft_graph 缺失或含无效节点",
            "重新编译 draft_graph，并校验其与预览节点一一对应",
            invalid_draft_nodes,
        )

        blocking = any(item["blocking"] for item in rules)
        repairable = not blocking and any(item.get("repairable") for item in rules)
        status = "blocked" if blocking else "needs_repair" if repairable else "runnable"
        return {
            "passed": status == "runnable",
            "blocking": blocking,
            "runnable": status == "runnable",
            "repairable": repairable,
            "status": status,
            "failed_node_ids": failed_code_nodes,
            "summary": (
                "Graph Validator 校验通过"
                if status == "runnable"
                else "存在需要重新生成的代码节点"
                if status == "needs_repair"
                else "Graph Validator 发现阻断问题"
            ),
            "rules": rules,
        }

    def _empty_validation_report(self, summary: str) -> dict[str, Any]:
        return {
            "passed": False,
            "blocking": True,
            "runnable": False,
            "repairable": False,
            "status": "blocked",
            "failed_node_ids": [],
            "summary": summary,
            "rules": [],
        }

    def _build_preflight_questions(
        self,
        missing_fields: list[str],
        agent_questions: object = None,
    ) -> list[dict[str, Any]]:
        model_questions = {
            _clean_text(item.get("field")): dict(item)
            for item in agent_questions
            if isinstance(item, dict) and _clean_text(item.get("field"))
        } if isinstance(agent_questions, list) else {}
        questions = []
        for field in list(dict.fromkeys(missing_fields))[:5]:
            question_config = PREFLIGHT_QUESTION_LABELS.get(
                field
            ) or EXECUTION_DETAIL_QUESTION_LABELS.get(field)
            if not question_config:
                continue
            model_question = model_questions.get(field, {})
            item = {
                "field": field,
                "label": question_config["label"],
                "question": _clean_text(model_question.get("question"))
                or question_config["question"],
                "options": question_config["options"],
                "stage": "interview_loop"
                if field in HARD_GATE_FIELDS
                else "execution_detail_interview",
            }
            rationale = _clean_text(model_question.get("rationale"))
            if rationale:
                item["rationale"] = rationale
            questions.append(item)
        return questions

    def _extract_constraints(self, source_text: str, supplement_text: str) -> list[str]:
        text = "\n".join([source_text, supplement_text])
        constraints = []
        for keyword in SECTION_KEYWORDS["constraints"]:
            value = _extract_section(text, [keyword])
            if value and value not in constraints:
                constraints.append(value)
        return constraints[:5]

    @staticmethod
    def _build_code_node_implementation(
        code: str,
        *,
        input_type: str = "object",
        output_type: str = "object",
    ) -> tuple[dict[str, Any], str]:
        """Build one code implementation without discarding the surrounding graph on failure."""
        try:
            return code_implementation(
                code, input_type=input_type, output_type=output_type
            ), "generated"
        except Exception as exc:  # noqa: BLE001 - normalize one generated-node failure
            message = _clean_text(exc)[:1000] or "代码实现校验失败"
            return {
                "type": "code",
                "status": "failed",
                "code": code,
                "dependencies": implementation_dependencies(code),
                "input_type": input_type,
                "output_type": output_type,
                "errors": [message],
                "test_results": [],
            }, "failed"

    def _build_node_summaries(self, spec: dict[str, Any]) -> list[dict[str, Any]]:
        """Compile summaries and preserve explicit multi-path semantics.

        The ordinary compiler still owns node creation.  A small structural
        pass then rewires a natural-language branch declaration into the same
        first-class conditional/classifier/aggregation graph that the runtime
        already supports.  This keeps the generated Graph a compiler product;
        callers never patch the resulting nodes or edges themselves.
        """
        summaries = self._build_linear_node_summaries(spec)
        return self._apply_declared_branch_structure(summaries)

    def _build_linear_node_summaries(self, spec: dict[str, Any]) -> list[dict[str, Any]]:
        is_word_flow = _is_word_to_markdown_request("", spec)
        detail_answers = spec.get("execution_details", {})
        nodes = [
            {
                "node_id": "n_start",
                "node_name": "开始：接收输入",
                "node_type": "start",
                "workflow_node_type": "start",
                "responsibility": f"接收输入来源：{spec['input_source']}",
                "inputs": [],
                "outputs": ["input"],
                "upstream": [],
                "downstream": [],
                "status": "generated",
                "todo": [],
                "annotation": f"输入来源：{spec['input_source']}",
                "implementation": {
                    "type": "start",
                "input_type": (
                    "file"
                    if is_word_flow
                    or re.search(r"(文件|文档|Word|PDF)", spec["input_source"], re.I)
                    else (
                        "list[object]"
                        if re.search(r"(列表|清单|数组|批量)", spec["input_source"], re.I)
                        else "string"
                    )
                ),
                },
            }
        ]

        previous_id = "n_start"
        # Word -> Markdown has a stable executable contract.  Keep its graph
        # independent from how the user happened to phrase the requirement so
        # an extra sentence such as "保留图片" never becomes a stray LLM node.
        steps = (
            [
                "解析 Word 正文、标题、表格和图片",
                "删除页眉页脚，保留正式正文",
                "生成 Markdown 文件并保留图片资源",
            ]
            if is_word_flow
            else spec["key_steps"]
        )
        # Dify marketplace workflows often describe one branch as a compact
        # chain such as "code node prepares context -> LLM drafts reply".
        # Preserve that executable topology instead of letting the first
        # classifier match the whole sentence as one generic LLM node.
        expanded_steps: list[str] = []
        for step in steps:
            parts = re.split(
                r"\s*(?:->|→|⟶|再由|然后由|随后由)\s*",
                _clean_text(step),
                maxsplit=1,
            )
            if len(parts) == 2 and re.search(
                r"(代码|脚本|清洗|解析|转换|整理)", parts[0], re.IGNORECASE
            ) and re.search(
                r"(大模型|语言模型|\bLLM\b|模型节点|调用模型)",
                parts[1],
                re.IGNORECASE,
            ):
                expanded_steps.extend([parts[0].strip(), parts[1].strip()])
            else:
                expanded_steps.append(_clean_text(step))
        steps = expanded_steps
        for index, step in enumerate(steps, start=1):
            classified_type = self._classify_step(step)
            if re.search(r"(?:迭代|遍历|逐项|每个|批量处理)", step, flags=re.IGNORECASE):
                classified_type = "iteration_container"
            elif re.search(r"(?:循环|重复|多次|\d+\s*次)", step, flags=re.IGNORECASE):
                classified_type = "loop_container"
            # Human-in-the-loop is a side-effect safety gate, not a generic
            # "please review this output" marker.  A pure computation step
            # may mention confirmation (for example, "判断是否需要人工确认")
            # without pausing the workflow.  Only explicit approval/review
            # actions or operations with external impact create the gate.
            requires_human_gate = bool(
                re.search(
                    r"(?:人工审核|审批|发送|发布|提交|支付|外部系统|邮件|通知|推送|调用第三方|写入(?:数据库|外部系统)|删除(?:数据|记录|文件))",
                    step,
                    flags=re.IGNORECASE,
                )
                or re.search(
                    r"确认后(?:执行|发送|发布|提交|支付|写入|删除|推送|通知)",
                    step,
                    flags=re.IGNORECASE,
                )
            )
            if requires_human_gate:
                confirm_id = f"n_confirm_{index}"
                nodes.append(
                    {
                        "node_id": confirm_id,
                        "node_name": f"确认：{step[:24]}",
                        "node_type": "human_in_loop",
                        "workflow_node_type": "human_in_loop",
                        "responsibility": "在具有外部影响的操作前等待用户明确确认",
                        "inputs": ["payload"],
                        "outputs": ["approved", "payload"],
                        "upstream": [previous_id],
                        "downstream": [],
                        "status": "generated",
                        "todo": [],
                        "annotation": "安全闸门：未确认时下游节点不会执行。",
                        "implementation": {
                            "type": "human_in_loop",
                            "prompt": f"即将执行：{step}。是否确认继续？",
                            "action_summary": step,
                        },
                    }
                )
                nodes[-2]["downstream"].append(confirm_id)
                previous_id = confirm_id
            node_type = classified_type
            node_id = f"n_{index}"
            node_name = f"步骤{index}：{step[:28]}"
            annotation = f"职责：{step}"
            node_status = "generated"
            implementation: dict[str, Any]
            summary_inputs = ["input" if previous_id == "n_start" else "output"]
            summary_outputs = ["output"]
            if is_word_flow and index == 1:
                node_type = "code"
                implementation, node_status = self._build_code_node_implementation(
                    word_parse_code(), input_type="file", output_type="object"
                )
                annotation = (
                    "使用 python-docx 解析正文、标题样式、表格、图片和页眉页脚。"
                )
            elif is_word_flow and re.search(r"(页眉|页脚)", step):
                node_type = "code"
                implementation, node_status = self._build_code_node_implementation(
                    header_footer_code(
                        _clean_text(detail_answers.get("header_footer_policy"))
                    ),
                    output_type="object",
                )
                annotation = (
                    "按用户确认的页眉页脚规则处理解析结果，不按正文相似度误删内容。"
                )
            elif is_word_flow and index == len(steps):
                node_type = "code"
                implementation, node_status = self._build_code_node_implementation(
                    word_render_code(
                        _clean_text(detail_answers.get("heading_mapping")),
                        _clean_text(detail_answers.get("image_output_dir")),
                        _clean_text(detail_answers.get("output_delivery")),
                    ),
                    output_type="object",
                )
                annotation = "按已确认的标题、图片和交付规则生成 Markdown 与图片清单。"
            elif classified_type == "document_extractor":
                node_type = "code"
                implementation, node_status = self._build_code_node_implementation(
                    document_extract_code(), input_type="file", output_type="string"
                )
                annotation = "使用已安装的 unstructured 完成真实文档内容抽取。"
            elif classified_type == "parameter_extractor":
                parameter_specs = self._build_parameter_extractor_specs(step)
                implementation = {
                    "type": "parameter_extractor",
                    "instruction": step,
                    "parameters": parameter_specs,
                }
                summary_outputs = [item["name"] for item in parameter_specs]
                annotation = "使用模型节点把上游文本解析为声明字段，供迭代、条件和后续节点引用。"
            elif classified_type == "variable_assigner":
                assignment_specs = self._build_variable_assigner_specs(step)
                implementation = {
                    "type": "variable_assigner",
                    "assignments": assignment_specs,
                }
                summary_outputs = [item["name"] for item in assignment_specs]
                annotation = "把上游引用物化为命名变量，供后续节点稳定引用。"
            elif classified_type == "question_classifier":
                implementation = {"type": "question_classifier", "classes": []}
                summary_outputs = []
                annotation = "使用意图识别节点把输入分流到已声明的业务分支。"
            elif classified_type == "ifelse":
                implementation = {"type": "ifelse", "conditions": []}
                summary_outputs = []
                annotation = "使用 IF/ELSE 条件节点按输入选择执行分支。"
            elif classified_type == "variable_aggregator":
                implementation = {"type": "variable_aggregator", "enable_grouping": False}
                annotation = "使用变量聚合器合并多路分支结果，保留第一个可用值。"
            elif classified_type == "template_transform":
                implementation = {"type": "template_transform", "template": "{{ input }}"}
                annotation = "使用模板转换节点输出稳定的文本格式。"
            elif classified_type == "http_request":
                implementation = {
                    "type": "http_request",
                    "url": "https://example.invalid/placeholder",
                    "method": "get",
                }
                annotation = "使用 HTTP 请求节点调用已声明的接口。"
            elif classified_type == "code":
                implementation, node_status = self._build_code_node_implementation(
                    json_transform_code(step), output_type="object"
                )
                annotation = "执行完整的 JSON 解析、空值清洗和结构化输出代码。"
            elif classified_type == "loop_container":
                repeat_match = re.search(r"(\d+)\s*次", step)
                repeat_count = int(repeat_match.group(1)) if repeat_match else 5
                implementation = {
                    "type": "loop_container",
                    "repeat_count": max(1, min(repeat_count, 100)),
                    "selection_mode": "max_score"
                    if re.search(r"(?:最佳|最优|择优|最高评分|最高分|评分最高)", step)
                    else "all",
                    "score_path": "score",
                    "body_steps": [{
                        "id": "candidate",
                        "title": "生成候选并评分",
                        "code": loop_candidate_code(step),
                    }],
                }
                annotation = "当前工作流内循环体；循环体不能再嵌套循环，可按 score 选择最佳结果。"
            elif classified_type == "iteration_container":
                iteration_uses_model = bool(
                    re.search(
                        r"(大模型|语言模型|\bLLM\b|模型节点|调用模型|生成正文|生成内容|生成文本|写作|改写|润色)",
                        step,
                        re.IGNORECASE,
                    )
                )
                implementation = {
                    "type": "iteration_container",
                    "parallelism": 1,
                    "flatten_output": False,
                    "body_steps": [{
                        "id": "item_handler",
                        "title": "逐项处理",
                        "type": "llm" if iteration_uses_model else "code",
                        "instruction": step,
                        "prompt": (
                            "你正在执行迭代体步骤：{step}\n"
                            "请根据当前章节对象生成该章节的完整正文，保持章节标题和叙事上下文，"
                            "只输出章节正文，不要输出解释。\n\n"
                            "当前章节：{{ item }}\n当前章节序号：{{ index }}"
                        ).format(step=step)
                        if iteration_uses_model
                        else "",
                        "code": loop_candidate_code(step)
                        if not iteration_uses_model
                        else "",
                    }],
                }
                annotation = (
                    "当前工作流内迭代体；每个章节进入独立模型子节点生成正文，"
                    "子画布不能再嵌套循环或迭代。"
                    if iteration_uses_model
                    else "当前工作流内迭代体；对输入列表逐项执行本地子画布，子画布不能再嵌套循环或迭代。"
                )
            elif classified_type == "tool":
                implementation = {
                    "type": "tool",
                    **_parse_tool_binding(
                        _clean_text(detail_answers.get("external_tool_binding"))
                    ),
                }
                annotation = "绑定用户确认的真实平台工具。"
            elif classified_type == "dataset_retrieval":
                implementation = {
                    "type": "dataset_retrieval",
                    "dataset_ids": _parse_dataset_ids(
                        _clean_text(detail_answers.get("dataset_binding"))
                    ),
                }
                annotation = "绑定用户确认的真实知识库。"
            else:
                implementation = {"type": "llm"}
            nodes.append(
                {
                    "node_id": node_id,
                    "node_name": node_name,
                    "node_type": node_type,
                    "workflow_node_type": node_type,
                    "responsibility": step,
                    "inputs": summary_inputs,
                    "outputs": summary_outputs,
                    "upstream": [previous_id],
                    "downstream": [],
                    "status": node_status,
                    "todo": [],
                    "annotation": annotation,
                    "implementation": implementation,
                }
            )
            if node_status == "failed":
                nodes[-1]["annotation"] = (
                    f"{annotation} 生成失败：{'; '.join(implementation.get('errors', []))}"
                )
                nodes[-1]["regeneration"] = {
                    "attempt_count": 0,
                    "suggest_model_switch": False,
                    "history": [],
                }
            nodes[-2]["downstream"].append(node_id)
            previous_id = node_id

        nodes.append(
            {
                "node_id": "n_end",
                "node_name": "结束：输出结果",
                "node_type": "end",
                "workflow_node_type": "end",
                "responsibility": f"输出期望结果：{spec['expected_output']}",
                "inputs": ["output"],
                "outputs": ["result"],
                "upstream": [previous_id],
                "downstream": [],
                "status": "generated",
                "todo": [],
                "annotation": f"期望输出：{spec['expected_output']}",
                "implementation": {"type": "end"},
            }
        )
        nodes[-2]["downstream"].append("n_end")
        return nodes

    @staticmethod
    def _apply_declared_branch_structure(
        nodes: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """Turn an explicit natural-language branch block into a DAG.

        The accepted conversational form is intentionally plain language:
        one classifier/condition step, two immediately following branch
        steps, and a later "variable aggregator"/"merge" step.  The model is
        free to phrase the steps naturally; the compiler only recognizes the
        already declared structure and assigns stable runtime handles.
        """
        gate_index = next(
            (
                index
                for index, item in enumerate(nodes)
                if item.get("workflow_node_type") in {"ifelse", "question_classifier"}
                and index > 0
                and index + 2 < len(nodes)
                and nodes[index + 1].get("workflow_node_type") not in {"end"}
                and nodes[index + 2].get("workflow_node_type") not in {"end"}
            ),
            None,
        )
        if gate_index is None:
            return nodes

        gate = nodes[gate_index]
        if gate.get("workflow_node_type") == "question_classifier":
            return SpecToGraphService._apply_question_classifier_branch_structure(
                nodes, gate_index
            )
        branch_one = nodes[gate_index + 1]
        join_types = {"variable_aggregator", "template_transform", "code"}
        immediate_join = nodes[gate_index + 2]
        compressed_branch_text = branch_one.get("responsibility", "")
        has_compressed_branches = bool(
            re.search(
                r"(或|分别|两个分支|无背景|本地化|通用|有国家|国家信息)",
                compressed_branch_text,
            )
        )
        if (
            immediate_join.get("workflow_node_type") in join_types
            and has_compressed_branches
        ):
            # Gemma may summarize two semantically distinct paths into one
            # sentence (for example, "use the general or localized expert
            # suggestion"). Materialize the second path here so the final
            # graph still has two executable branches and an explicit join.
            join_index = gate_index + 2
            branch_two = {
                **branch_one,
                "node_id": f"{branch_one['node_id']}_branch_2",
                "node_name": f"{branch_one.get('node_name', '分支处理')}（第二分支）",
                "responsibility": f"{compressed_branch_text}（第二分支）",
                "upstream": [],
                "downstream": [],
                "todo": list(branch_one.get("todo", [])),
                "implementation": dict(branch_one.get("implementation", {})),
            }
            nodes.insert(join_index, branch_two)
            join_index += 1
        else:
            branch_two = nodes[gate_index + 2]
            join_index = next(
                (
                    index
                    for index in range(gate_index + 3, len(nodes))
                    if nodes[index].get("workflow_node_type") in join_types
                ),
                None,
            )
        if join_index is None:
            return nodes
        join = nodes[join_index]

        previous_id = gate.get("upstream", [""])[0]
        if not previous_id:
            return nodes
        gate_handle = str(uuid4())
        else_handle = str(uuid4())
        gate_type = gate.get("workflow_node_type")
        gate["downstream"] = [branch_one["node_id"], branch_two["node_id"]]
        gate["branch_handle_by_target"] = {
            branch_one["node_id"]: gate_handle,
            branch_two["node_id"]: else_handle,
        }
        gate["implementation"] = {
            "type": gate_type,
            "input_name": "query" if gate_type == "question_classifier" else "input",
            "classes": [
                {
                    "query": branch_one.get("responsibility", "第一分支"),
                    "label": "branch_1",
                    "branch_type": "if",
                    "source_handle_id": gate_handle,
                },
                {
                    "query": branch_two.get("responsibility", "第二分支"),
                    "label": "branch_2",
                    "branch_type": "else",
                    "source_handle_id": else_handle,
                },
            ],
            "else_source_handle_id": else_handle,
            "conditions": [
                {
                    "variable_name": "input",
                    "condition_type": (
                        "is_empty"
                        if re.search(r"(为空|没有|缺失|未提供)", gate.get("responsibility", ""))
                        else "is_not_empty"
                    ),
                    "value": "",
                    "operator": "and",
                    "branch_type": "if",
                    "source_handle_id": gate_handle,
                }
            ],
        }
        branch_one["upstream"] = [gate["node_id"]]
        branch_two["upstream"] = [gate["node_id"]]
        branch_one["branch_input_source"] = previous_id
        branch_two["branch_input_source"] = previous_id
        branch_one["downstream"] = [join["node_id"]]
        branch_two["downstream"] = [join["node_id"]]
        join["upstream"] = [branch_one["node_id"], branch_two["node_id"]]
        for item in nodes:
            if item["node_id"] in {
                join["node_id"],
                branch_one["node_id"],
                branch_two["node_id"],
            }:
                continue
            if join["node_id"] in item.get("downstream", []):
                item["downstream"] = [
                    value for value in item["downstream"] if value != join["node_id"]
                ]
        return nodes

    @staticmethod
    def _apply_question_classifier_branch_structure(
        nodes: list[dict[str, Any]],
        gate_index: int,
    ) -> list[dict[str, Any]]:
        """Compile a classifier into labelled multi-node branch paths.

        Marketplace workflows commonly put more than one node in each
        classifier path (for example, retrieve ticket context and then draft
        a reply).  The natural-language compiler keeps those nodes grouped by
        the explicit branch labels in the user's description and connects
        every path to the first declared merge node.
        """
        gate = nodes[gate_index]
        join_types = {"variable_aggregator", "template_transform"}
        join_index = next(
            (
                index
                for index in range(gate_index + 1, len(nodes))
                if nodes[index].get("workflow_node_type") in join_types
            ),
            None,
        )
        if join_index is None:
            return nodes

        candidates = nodes[gate_index + 1 : join_index]
        groups: dict[str, list[dict[str, Any]]] = {}
        current_label = ""
        label_patterns = [
            ("return", r"(退货|退款|退换|售后)"),
            ("account", r"(账户|账号|登录|密码)"),
            ("product", r"(产品|商品|使用|安装|功能|技术)"),
            ("billing", r"(账单|付款|支付|发票)"),
            ("other", r"(其他|无法分类|通用|兜底)"),
        ]
        for item in candidates:
            responsibility = str(item.get("responsibility", ""))
            label = next(
                (
                    alias
                    for alias, pattern in label_patterns
                    if re.search(pattern, responsibility, flags=re.IGNORECASE)
                ),
                "",
            )
            if not label:
                marker = re.search(
                    r"([^\s：:，,。]{1,16})(?:类|分类|分支|路径)",
                    responsibility,
                )
                if marker:
                    label = marker.group(1)
            if label:
                current_label = label
            if not current_label:
                current_label = f"branch_{len(groups) + 1}"
            groups.setdefault(current_label, []).append(item)

        generic_branch_block = any(
            re.search(r"(各分支|每个分支|分别|四个路径|多个路径)", str(item.get("responsibility", "")))
            for item in candidates
        )
        declared_labels: list[str] = []
        for alias, pattern in label_patterns:
            if re.search(pattern, str(gate.get("responsibility", "")), flags=re.IGNORECASE):
                declared_labels.append(alias)
        if generic_branch_block and len(declared_labels) >= 3 and len(candidates) >= 2:
            # Gemma often compresses a repeated branch chain into two generic
            # steps ("each path prepares context" and "each path drafts").
            # Expand that declared sequence into one independent path per
            # classifier class while retaining the compiler as the owner of
            # all generated node IDs and edges.
            expanded_groups: dict[str, list[dict[str, Any]]] = {}
            for branch_index, label in enumerate(declared_labels, start=1):
                branch_nodes: list[dict[str, Any]] = []
                for item_index, item in enumerate(candidates, start=1):
                    if branch_index == 1:
                        branch_node = item
                    else:
                        branch_node = deepcopy(item)
                        branch_node["node_id"] = f"{item['node_id']}_{label}_{item_index}"
                    branch_node["node_name"] = (
                        f"{branch_node.get('node_name', '分支节点')}（{label}类分支）"
                    )
                    branch_node["responsibility"] = (
                        f"{label}类分支：{branch_node.get('responsibility', '')}"
                    )
                    branch_nodes.append(branch_node)
                expanded_groups[label] = branch_nodes
            nodes[gate_index + 1 : join_index] = [
                item for branch_nodes in expanded_groups.values() for item in branch_nodes
            ]
            groups = expanded_groups
            join_index = gate_index + 1 + sum(len(item) for item in groups.values())
            join = nodes[join_index]

        if len(groups) < 3:
            return nodes

        join = nodes[join_index]
        previous_id = gate.get("upstream", [""])[0]
        if not previous_id:
            return nodes

        branch_handle_by_first_node: dict[str, str] = {}
        branch_classes: list[dict[str, Any]] = []
        terminal_ids: list[str] = []
        first_ids: list[str] = []
        for group_index, (label, branch_nodes) in enumerate(groups.items(), start=1):
            handle = str(uuid4())
            first_ids.append(branch_nodes[0]["node_id"])
            branch_handle_by_first_node[branch_nodes[0]["node_id"]] = handle
            branch_classes.append(
                {
                    "query": f"{label}类工单或请求",
                    "label": label,
                    "branch_type": "class",
                    "source_handle_id": handle,
                }
            )
            for node_index, item in enumerate(branch_nodes):
                item["upstream"] = [
                    gate["node_id"] if node_index == 0 else branch_nodes[node_index - 1]["node_id"]
                ]
                item["downstream"] = [
                    join["node_id"]
                    if node_index == len(branch_nodes) - 1
                    else branch_nodes[node_index + 1]["node_id"]
                ]
                item.pop("branch_input_source", None)
                if node_index == 0:
                    item["branch_input_source"] = previous_id
            terminal_ids.append(branch_nodes[-1]["node_id"])

        gate["downstream"] = first_ids
        gate["branch_handle_by_target"] = branch_handle_by_first_node
        gate["implementation"] = {
            "type": "question_classifier",
            "input_name": "query",
            "classes": branch_classes,
        }
        join["upstream"] = terminal_ids
        branch_node_ids = {
            item["node_id"] for branch_nodes in groups.values() for item in branch_nodes
        }
        for item in nodes:
            if item["node_id"] in branch_node_ids or item["node_id"] == join["node_id"]:
                continue
            if join["node_id"] in item.get("downstream", []):
                item["downstream"] = [
                    value for value in item["downstream"] if value != join["node_id"]
                ]
        return nodes

    def _classify_step(self, step: str) -> str:
        for node_type, pattern in NODE_CLASSIFICATION_RULES:
            if re.search(pattern, step, flags=re.IGNORECASE):
                return node_type
        return "llm"

    @staticmethod
    def _build_parameter_extractor_specs(step: str) -> list[dict[str, Any]]:
        """Derive a small declared schema from the natural-language step.

        The model node remains responsible for extraction at runtime.  This
        deterministic compiler only chooses the declared output contract so a
        Dify-style ``LLM -> structured JSON -> iteration`` description does
        not collapse into a generic code node.
        """
        if re.search(r"(章节|chapter)", step, flags=re.IGNORECASE):
            return [{
                "name": "chapters",
                "type": "array[object]",
                "description": "按顺序排列的章节对象列表",
                "required": True,
            }]
        if re.search(r"(列表|清单|数组|items?)", step, flags=re.IGNORECASE):
            return [{
                "name": "items",
                "type": "array[object]",
                "description": "供后续逐项处理的结构化对象列表",
                "required": True,
            }]
        return [{
            "name": "value",
            "type": "array[object]",
            "description": "从上游文本提取的结构化结果",
            "required": True,
        }]

    @staticmethod
    def _build_variable_assigner_specs(step: str) -> list[dict[str, Any]]:
        match = re.search(
            r"(?:命名为|叫做|设置变量|变量名(?:为|是))\s*([A-Za-z_][A-Za-z0-9_-]*)",
            step,
            flags=re.IGNORECASE,
        )
        name = match.group(1) if match else "value"
        return [{
            "name": name,
            "type": "object",
            "value_source": "previous",
            "description": step[:180],
            "required": False,
        }]

    @staticmethod
    def _parameter_output_variable_type(parameter_type: object) -> str:
        return {
            "string": "string",
            "select": "string",
            "number": "float",
            "bool": "boolean",
            "array[string]": "list[string]",
            "array[number]": "list[float]",
            "array[object]": "list[object]",
            "object": "object",
        }.get(str(parameter_type or "string"), "string")

    def _build_mermaid(self, node_summaries: list[dict[str, Any]]) -> str:
        lines = ["flowchart TD"]
        for node in node_summaries:
            lines.append(f'  {node["node_id"]}["{_mermaid_label(node["node_name"])}"]')
        for node in node_summaries:
            for downstream in node.get("downstream", []):
                lines.append(f"  {node['node_id']} --> {downstream}")
        return "\n".join(lines)

    def _build_draft_graph(
        self,
        node_summaries: list[dict[str, Any]],
        model_config: dict[str, Any],
    ) -> dict[str, Any]:
        id_map = {item["node_id"]: str(uuid4()) for item in node_summaries}
        nodes = []
        edges = []
        output_name_by_node: dict[str, str] = {}
        output_type_by_node: dict[str, str] = {}

        for index, item in enumerate(node_summaries):
            workflow_type = item["workflow_node_type"]
            node_id = id_map[item["node_id"]]
            previous = item["upstream"][0] if item.get("upstream") else ""
            previous_uuid = id_map.get(previous)
            previous_output = output_name_by_node.get(previous, "output")
            value_source = item.get("branch_input_source") or previous
            value_source_uuid = id_map.get(value_source)
            value_source_output = output_name_by_node.get(value_source, "output")
            base = {
                "id": node_id,
                "source_node_id": item["node_id"],
                "node_type": workflow_type,
                "title": item["node_name"][:50],
                "description": item.get("annotation") or item.get("responsibility", ""),
                "position": {"x": index * 280, "y": 0},
                "implementation_status": item.get("status", "generated"),
            }
            if workflow_type == "start":
                input_type = item.get("implementation", {}).get("input_type", "string")
                base["inputs"] = [
                    _variable(
                        "input",
                        item["responsibility"],
                        _literal_value(""),
                        True,
                        input_type,
                    )
                ]
                output_name_by_node[item["node_id"]] = "input"
                output_type_by_node[item["node_id"]] = input_type
            elif workflow_type == "end":
                base["outputs"] = [
                    _variable(
                        "result",
                        item["responsibility"],
                        _variable_ref(previous_uuid, previous_output)
                        if previous_uuid
                        else _literal_value(""),
                        True,
                        output_type_by_node.get(previous, "string"),
                    )
                ]
            elif workflow_type == "llm":
                base.update(
                    {
                        "prompt": self._build_llm_prompt(item),
                        "model_config": dict(model_config),
                        "output_parser": "none",
                        "inputs": [
                            _variable(
                                "input",
                                item["responsibility"],
                                _variable_ref(value_source_uuid, value_source_output)
                                if value_source_uuid
                                else _literal_value(""),
                                True,
                            )
                        ],
                        "outputs": [
                            _variable(
                                "output", "节点生成结果", {"type": "generated"}, True
                            )
                        ],
                    }
                )
                output_name_by_node[item["node_id"]] = "output"
                output_type_by_node[item["node_id"]] = "string"
            elif workflow_type == "parameter_extractor":
                implementation = item.get("implementation", {})
                parameter_specs = [
                    value
                    for value in implementation.get("parameters", [])
                    if isinstance(value, dict) and value.get("name")
                ]
                base.update(
                    {
                        "instruction": implementation.get("instruction", item["responsibility"]),
                        "model_config": dict(model_config),
                        "inputs": [
                            _variable(
                                "query",
                                item["responsibility"],
                                _variable_ref(previous_uuid, previous_output)
                                if previous_uuid
                                else _literal_value(""),
                                True,
                            )
                        ],
                        "parameters": parameter_specs,
                        "outputs": [
                            _variable(
                                parameter["name"],
                                parameter.get("description", "结构化提取字段"),
                                {"type": "generated"},
                                bool(parameter.get("required", True)),
                                self._parameter_output_variable_type(parameter.get("type")),
                            )
                            for parameter in parameter_specs
                        ],
                    }
                )
                if parameter_specs:
                    selected_parameter = next(
                        (
                            parameter
                            for parameter in parameter_specs
                            if str(parameter.get("type", "")).startswith("array[")
                        ),
                        parameter_specs[0],
                    )
                    output_name_by_node[item["node_id"]] = selected_parameter["name"]
                    output_type_by_node[item["node_id"]] = self._parameter_output_variable_type(
                        selected_parameter.get("type")
                    )
            elif workflow_type == "variable_assigner":
                implementation = item.get("implementation", {})
                assignment_specs = [
                    value
                    for value in implementation.get("assignments", [])
                    if isinstance(value, dict) and value.get("name")
                ]
                assignments = [
                    _variable(
                        assignment["name"],
                        assignment.get("description", "变量赋值"),
                        _variable_ref(previous_uuid, previous_output)
                        if previous_uuid and assignment.get("value_source") == "previous"
                        else _literal_value(""),
                        bool(assignment.get("required", False)),
                        assignment.get("type", "object"),
                    )
                    for assignment in assignment_specs
                ]
                base.update(
                    {
                        "assignments": assignments,
                        "inputs": assignments,
                        "outputs": [
                            _variable(
                                assignment["name"],
                                assignment.get("description", "变量赋值结果"),
                                {"type": "generated"},
                                False,
                                assignment.get("type", "object"),
                            )
                            for assignment in assignment_specs
                        ],
                    }
                )
                if assignment_specs:
                    output_name_by_node[item["node_id"]] = assignment_specs[0]["name"]
                    output_type_by_node[item["node_id"]] = assignment_specs[0].get("type", "object")
            elif workflow_type in {"question_classifier", "ifelse"}:
                implementation = item.get("implementation", {})
                branch_input_source = item.get("upstream", [previous])[0] if item.get("upstream") else previous
                branch_input_uuid = id_map.get(branch_input_source)
                branch_input_output = output_name_by_node.get(branch_input_source, "output")
                input_name = "query" if workflow_type == "question_classifier" else "input"
                base["inputs"] = [
                    _variable(
                        input_name,
                        item["responsibility"],
                        _variable_ref(branch_input_uuid, branch_input_output)
                        if branch_input_uuid else _literal_value(""),
                        True,
                    )
                ]
                base["outputs"] = []
                if workflow_type == "question_classifier":
                    base["classes"] = [
                        {
                            "query": value.get("query", ""),
                            "node_id": "",
                            "node_type": "",
                            "source_handle_id": value.get("source_handle_id"),
                        }
                        for value in implementation.get("classes", [])
                    ]
                    base["model_config"] = dict(model_config)
                else:
                    base["classes"] = implementation.get("conditions", [])
                    base["else_source_handle_id"] = implementation.get(
                        "else_source_handle_id"
                    )
            elif workflow_type == "variable_aggregator":
                implementation = item.get("implementation", {})
                upstream_ids = item.get("upstream", [])
                base["inputs"] = [
                    _variable(
                        f"branch_{input_index + 1}",
                        f"分支 {upstream_id} 的输出",
                        _variable_ref(
                            id_map[upstream_id],
                            output_name_by_node.get(upstream_id, "output"),
                        ),
                        False,
                        output_type_by_node.get(upstream_id, "object"),
                    )
                    for input_index, upstream_id in enumerate(upstream_ids)
                    if upstream_id in id_map
                ] or [
                    _variable(
                        "input",
                        item["responsibility"],
                        _variable_ref(previous_uuid, previous_output)
                        if previous_uuid else _literal_value(""),
                        True,
                    )
                ]
                base["enable_grouping"] = False
                base["groups"] = []
                base["outputs"] = [_variable("output", "聚合结果", {"type": "generated"}, True, "object")]
                output_name_by_node[item["node_id"]] = "output"
                output_type_by_node[item["node_id"]] = "object"
            elif workflow_type == "template_transform":
                implementation = item.get("implementation", {})
                upstream_ids = item.get("upstream", [])
                base["template"] = implementation.get("template", "{{ input }}")
                base["inputs"] = [
                    _variable(
                        f"branch_{input_index + 1}" if len(upstream_ids) > 1 else "input",
                        f"上游 {upstream_id} 的输出",
                        _variable_ref(
                            id_map[upstream_id],
                            output_name_by_node.get(upstream_id, "output"),
                        ),
                        False,
                        output_type_by_node.get(upstream_id, "object"),
                    )
                    for input_index, upstream_id in enumerate(upstream_ids)
                    if upstream_id in id_map
                ]
                base["outputs"] = [_variable("output", "模板转换结果", {"type": "generated"}, True, "string")]
                output_name_by_node[item["node_id"]] = "output"
                output_type_by_node[item["node_id"]] = "string"
            elif workflow_type == "http_request":
                implementation = item.get("implementation", {})
                base.update(
                    {
                        "url": implementation.get("url"),
                        "method": implementation.get("method", "get"),
                        "inputs": [
                            _variable(
                                "input",
                                item["responsibility"],
                                _variable_ref(previous_uuid, previous_output)
                                if previous_uuid else _literal_value(""),
                                False,
                                "string",
                                {"type": "params"},
                            )
                        ],
                        "outputs": [
                            _variable("status_code", "HTTP 状态码", {"type": "generated"}, True, "int"),
                            _variable("text", "HTTP 响应正文", {"type": "generated"}, True, "string"),
                        ],
                    }
                )
                output_name_by_node[item["node_id"]] = "text"
                output_type_by_node[item["node_id"]] = "string"
            elif workflow_type == "code":
                implementation = item.get("implementation", {})
                upstream_ids = item.get("upstream", [])
                input_names = implementation.get("input_names", [])
                if len(upstream_ids) > 1 and len(input_names) == len(upstream_ids):
                    code_inputs = [
                        _variable(
                            input_names[input_index],
                            f"并行分支 {upstream_id} 的输出",
                            _variable_ref(
                                id_map[upstream_id],
                                output_name_by_node.get(upstream_id, "output"),
                            ),
                            True,
                            "object",
                        )
                        for input_index, upstream_id in enumerate(upstream_ids)
                    ]
                else:
                    # A reference must keep the producer's real runtime type.
                    # In particular, an iteration container emits
                    # ``list[object]``. Treating that as ``object`` causes the
                    # generic variable helper to coerce the list through
                    # ``dict(...)`` and silently changes downstream data.
                    inferred_input_type = output_type_by_node.get(value_source)
                    code_inputs = [
                        _variable(
                            "input",
                            item["responsibility"],
                            _variable_ref(value_source_uuid, value_source_output)
                            if value_source_uuid
                            else _literal_value(""),
                            True,
                            inferred_input_type or implementation.get("input_type", "object"),
                        )
                    ]
                base.update(
                    {
                        "code": implementation.get("code", ""),
                        "dependencies": implementation.get("dependencies", []),
                        "implementation_errors": implementation.get("errors", []),
                        "regeneration": item.get("regeneration", {}),
                        "inputs": code_inputs,
                        "outputs": [
                            _variable(
                                "output",
                                "代码节点输出",
                                {"type": "generated"},
                                True,
                                implementation.get("output_type", "object"),
                            )
                        ],
                    }
                )
                output_name_by_node[item["node_id"]] = "output"
                output_type_by_node[item["node_id"]] = implementation.get(
                    "output_type", "object"
                )
            elif workflow_type == "loop_container":
                implementation = item.get("implementation", {})
                selection_mode = implementation.get("selection_mode", "all")
                base.update(
                    {
                        "repeat_count": implementation.get("repeat_count", 5),
                        "selection_mode": selection_mode,
                        "score_path": implementation.get("score_path", "score"),
                        "canvas_width": 920,
                        "canvas_height": 360,
                        "body_steps": [],
                        "inputs": [
                            _variable(
                                "seed", item["responsibility"],
                                _variable_ref(previous_uuid, previous_output)
                                if previous_uuid else _literal_value(""),
                                True, output_type_by_node.get(previous, "string"),
                            )
                        ],
                        "outputs": [
                            _variable("outputs", "循环结果", {"type": "generated"}, True, "list[object]"),
                            _variable("selected", "择优结果", {"type": "generated"}, True, "object"),
                        ],
                    }
                )
                # 保留全部结果时，下游必须引用 outputs；只有明确选择策略时
                # 才能引用 selected。否则生成的图会看似连通但传递 None。
                output_name_by_node[item["node_id"]] = "selected" if selection_mode != "all" else "outputs"
                output_type_by_node[item["node_id"]] = "object" if selection_mode != "all" else "list[object]"
            elif workflow_type == "iteration_container":
                implementation = item.get("implementation", {})
                base.update(
                    {
                        "parallelism": implementation.get("parallelism", 1),
                        "flatten_output": implementation.get("flatten_output", False),
                        "canvas_width": 920,
                        "canvas_height": 360,
                        "body_steps": [],
                        "inputs": [
                            _variable(
                                "items", item["responsibility"],
                                _variable_ref(previous_uuid, previous_output)
                                if previous_uuid else _literal_value("[]"),
                                True, "list[object]",
                            )
                        ],
                        "outputs": [
                            _variable("outputs", "逐项处理结果", {"type": "generated"}, True, "list[object]"),
                        ],
                    }
                )
                output_name_by_node[item["node_id"]] = "outputs"
                output_type_by_node[item["node_id"]] = "list[object]"
            elif workflow_type == "human_in_loop":
                implementation = item.get("implementation", {})
                base.update(
                    {
                        "prompt": implementation.get("prompt", "该操作将产生外部影响，是否确认继续？"),
                        "action_summary": implementation.get("action_summary", item["responsibility"]),
                        "inputs": [
                            _variable(
                                "payload", item["responsibility"],
                                _variable_ref(previous_uuid, previous_output)
                                if previous_uuid else _literal_value(""),
                                True, output_type_by_node.get(previous, "object"),
                            )
                        ],
                        "outputs": [
                            _variable("approved", "是否已确认", {"type": "generated"}, True, "boolean"),
                            _variable("request", "人工确认请求", {"type": "generated"}, True, "object"),
                            _variable("payload", "已确认后继续传递的输入", {"type": "generated"}, True, "object"),
                        ],
                    }
                )
                output_name_by_node[item["node_id"]] = "payload"
                output_type_by_node[item["node_id"]] = "object"
            elif workflow_type == "tool":
                implementation = item.get("implementation", {})
                base.update(
                    {
                        "type": implementation.get("type", ""),
                        "provider_id": implementation.get("provider_id", ""),
                        "tool_id": implementation.get("tool_id", ""),
                        "params": implementation.get("params", {}),
                        "inputs": [
                            _variable(
                                "input",
                                item["responsibility"],
                                _variable_ref(previous_uuid, previous_output)
                                if previous_uuid
                                else _literal_value(""),
                                True,
                            )
                        ],
                        "outputs": [
                            _variable(
                                "text", "工具节点输出", {"type": "generated"}, True
                            )
                        ],
                    }
                )
                output_name_by_node[item["node_id"]] = "text"
                output_type_by_node[item["node_id"]] = "string"
            elif workflow_type == "dataset_retrieval":
                implementation = item.get("implementation", {})
                base.update(
                    {
                        "dataset_ids": implementation.get("dataset_ids", []),
                        "retrieval_config": {
                            "retrieval_strategy": "semantic",
                            "k": 4,
                            "score": 0,
                        },
                        "inputs": [
                            _variable(
                                "query",
                                item["responsibility"],
                                _variable_ref(previous_uuid, previous_output)
                                if previous_uuid
                                else _literal_value(""),
                                True,
                            )
                        ],
                        "outputs": [
                            _variable(
                                "combine_documents",
                                "知识库召回结果",
                                {"type": "generated"},
                                True,
                            )
                        ],
                    }
                )
                output_name_by_node[item["node_id"]] = "combine_documents"
                output_type_by_node[item["node_id"]] = "string"
            elif workflow_type == "document_extractor":
                base.update(
                    {
                        "is_array_file": False,
                        "output_var_name": "contents",
                        "inputs": [
                            _variable(
                                "files",
                                item["responsibility"],
                                _literal_value(""),
                                True,
                            )
                        ],
                        "outputs": [
                            _variable(
                                "contents", "文档提取内容", {"type": "generated"}, True
                            )
                        ],
                    }
                )
                output_name_by_node[item["node_id"]] = "contents"
                output_type_by_node[item["node_id"]] = "string"
            nodes.append(base)
            if workflow_type in {"loop_container", "iteration_container"}:
                implementation = item.get("implementation", {})
                body_steps = implementation.get("body_steps", [])
                body_step = body_steps[0] if body_steps and isinstance(body_steps[0], dict) else {}
                body_type = body_step.get("type", "code")
                body_code = body_step.get("code", "")
                body_code_id = str(uuid4())
                body_parent_id = id_map[item["node_id"]]
                body_label = "迭代处理" if workflow_type == "iteration_container" else "循环处理"
                body_inputs = (
                    [
                        _variable("item", "当前迭代项", {"type": "generated"}, True, "object", {"runtime_context": "item"}),
                        _variable("index", "当前迭代序号", {"type": "generated"}, True, "int", {"runtime_context": "index"}),
                    ]
                    if workflow_type == "iteration_container"
                    else [
                        _variable("seed", "循环固定输入", {"type": "generated"}, True, output_type_by_node.get(previous, "object"), {"runtime_context": "seed"}),
                        _variable("index", "当前循环序号", {"type": "generated"}, True, "int", {"runtime_context": "index"}),
                    ]
                )
                # 循环/迭代体左右边界就是运行时入口/出口，不再生成 loop_start / loop_end
                # 这两个占位节点。子节点通过 meta 显式读取当前轮次上下文。
                if body_type == "llm":
                    nodes.append({
                        "id": body_code_id,
                        "node_type": "llm",
                        "parent_id": body_parent_id,
                        "title": f"{body_label}_{item['node_id']}",
                        "description": f"{body_label}体内按当前迭代项调用模型",
                        "position": {"x": 250, "y": 128},
                        "prompt": body_step.get(
                            "prompt",
                            "请根据当前迭代项生成可继续传递的结果：{{ item }}",
                        ),
                        "output_parser": "none",
                        "model_config": dict(model_config),
                        "inputs": body_inputs,
                        "outputs": [
                            _variable("output", "迭代模型结果", {"type": "generated"}, True, "string"),
                        ],
                    })
                else:
                    nodes.append({
                        "id": body_code_id,
                        "node_type": "code",
                        "parent_id": body_parent_id,
                        "title": f"{body_label}_{item['node_id']}",
                        "description": f"{body_label}体内的首个可编辑代码节点",
                        "position": {"x": 250, "y": 128},
                        "code": body_code or "def main(params):\n    return {'output': params.get('item'), 'score': params.get('index', 0)}\n",
                        "inputs": body_inputs,
                        "outputs": [
                            _variable("output", "循环处理结果", {"type": "generated"}, True, "object"),
                            _variable("score", "结果评分", {"type": "generated"}, True, "int"),
                        ],
                    })

        for item in node_summaries:
            for downstream in item.get("downstream", []):
                edges.append(
                    {
                        "id": str(uuid4()),
                        "source": id_map[item["node_id"]],
                        "source_type": item["workflow_node_type"],
                        "source_handle_id": item.get("branch_handle_by_target", {}).get(downstream),
                        "target": id_map[downstream],
                        "target_type": next(
                            node["workflow_node_type"]
                            for node in node_summaries
                            if node["node_id"] == downstream
                        ),
                    }
                )
        return {"nodes": nodes, "edges": edges}

    def _build_llm_prompt(self, node_summary: dict[str, Any]) -> str:
        return LLM_NODE_PROMPT_TEMPLATE.format(
            node_name=node_summary["node_name"],
            responsibility=node_summary["responsibility"],
        )

    def _resolve_model_config(
        self, data: dict[str, Any], account: Account
    ) -> dict[str, Any]:
        origin_model_config = (
            data.get("model_config")
            if isinstance(data.get("model_config"), dict)
            else {}
        )
        parameters = (
            origin_model_config.get("parameters")
            if isinstance(origin_model_config, dict)
            else {}
        )
        if not isinstance(parameters, dict):
            parameters = {}
        merged_parameters = {
            **DEFAULT_MODEL_PARAMETERS,
            **parameters,
        }

        runtime_config = None
        runtime_config_id = ""
        if origin_model_config:
            runtime_config_id = (
                origin_model_config.get("runtime_config_id")
                or origin_model_config.get("config_id")
                or ""
            )
        if runtime_config_id:
            try:
                runtime_config_uuid = UUID(str(runtime_config_id))
            except (TypeError, ValueError) as exc:
                raise ValidateErrorException("模型运行配置ID格式错误") from exc
            runtime_config = (
                self.db.session.query(UserRuntimeConfig)
                .filter(
                    UserRuntimeConfig.id == runtime_config_uuid,
                    UserRuntimeConfig.account_id == account.id,
                    UserRuntimeConfig.config_type == "chat_model",
                )
                .one_or_none()
            )
            if not runtime_config:
                raise ValidateErrorException("模型运行配置不存在或无权限访问")
        else:
            runtime_config = (
                self.db.session.query(UserRuntimeConfig)
                .filter(
                    UserRuntimeConfig.account_id == account.id,
                    UserRuntimeConfig.config_type == "chat_model",
                )
                .order_by(
                    UserRuntimeConfig.updated_at.desc(),
                    UserRuntimeConfig.created_at.desc(),
                )
                .first()
            )

        if not runtime_config:
            return {
                "runtime_config_id": "",
                "parameters": merged_parameters,
            }

        extra = runtime_config.extra if isinstance(runtime_config.extra, dict) else {}
        return {
            "runtime_config_id": str(runtime_config.id),
            "account_id": str(account.id),
            "display_name": runtime_config.display_name,
            "model": runtime_config.model_name,
            "provider_style": extra.get("provider_style", "openai"),
            "parameters": merged_parameters,
        }

    def _unique_tool_call_name(self, name: str, account: Account) -> str:
        base = _slugify_tool_name(name)
        candidate = base
        index = 1
        while (
            self.db.session.query(Workflow)
            .filter(
                Workflow.account_id == account.id,
                Workflow.tool_call_name == candidate,
            )
            .one_or_none()
        ):
            suffix = f"_{index}"
            candidate = f"{base[: 50 - len(suffix)]}{suffix}"
            index += 1
        return candidate

    def _get_current_versions(
        self,
        assets: list[SolutionAsset],
        account: Account,
    ) -> dict[str, SolutionAssetVersion]:
        version_ids = [
            asset.current_version_id for asset in assets if asset.current_version_id
        ]
        if not version_ids:
            return {}
        versions = (
            self.db.session.query(SolutionAssetVersion)
            .filter(
                SolutionAssetVersion.account_id == account.id,
                SolutionAssetVersion.id.in_(version_ids),
            )
            .all()
        )
        return {str(version.id): version for version in versions}

    def _dump_asset(
        self, asset: SolutionAsset, version: SolutionAssetVersion | None
    ) -> dict[str, Any]:
        return {
            "id": str(asset.id),
            "workflow_id": str(asset.workflow_id) if asset.workflow_id else "",
            "current_version_id": str(asset.current_version_id)
            if asset.current_version_id
            else "",
            "name": asset.name,
            "asset_type": asset.asset_type,
            "source_type": asset.source_type,
            "status": asset.status,
            "description": asset.description,
            "metadata": asset.asset_metadata or {},
            "version": self._dump_version(version) if version else None,
            "updated_at": datetime_to_timestamp(asset.updated_at),
            "created_at": datetime_to_timestamp(asset.created_at),
        }

    def _dump_version(self, version: SolutionAssetVersion | None) -> dict[str, Any]:
        if version is None:
            return {}
        node_summaries = version.node_summaries or []
        mermaid = (
            self._build_mermaid(node_summaries) if node_summaries else version.mermaid
        )
        return {
            "id": str(version.id),
            "asset_id": str(version.asset_id),
            "workflow_id": str(version.workflow_id) if version.workflow_id else "",
            "version_number": version.version_number,
            "source_text": version.source_text,
            "supplement_text": version.supplement_text,
            "spec": version.spec or {},
            "mermaid": mermaid,
            "node_summaries": node_summaries,
            "node_notes": version.node_notes or [],
            "change_summary": version.change_summary or [],
            "draft_graph": version.draft_graph or {},
            "generation_source": version.generation_source,
            "snapshot": version.snapshot or {},
        }
