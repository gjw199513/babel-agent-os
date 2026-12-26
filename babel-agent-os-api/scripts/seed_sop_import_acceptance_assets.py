#!/usr/bin/env python
# pyright: reportArgumentType=false, reportAttributeAccessIssue=false
"""Run three end-to-end SOP-import acceptance cases and keep their assets visible.

The runner uses the real SOP session -> chat -> preview -> experience -> confirm
chain.  The model boundary is replaced with the supervisor's deterministic stage
runner so this local acceptance pass validates the compiler and Workflow runtime
without depending on a remote model response.
"""
from __future__ import annotations

import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator, cast
from unittest.mock import patch
from uuid import UUID

from docx import Document
from docx.shared import Inches
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from PIL import Image

API_ROOT = Path(__file__).resolve().parents[1]
if str(API_ROOT) not in sys.path:
    sys.path.insert(0, str(API_ROOT))

from app.http.app import app
from app.http.module import injector
from internal.core.agentos import SpecToGraphSupervisor
from internal.model import Account, SpecToGraphTask, UserRuntimeConfig, Workflow
from internal.service import LanguageModelService, SpecToGraphService, WorkflowService
from internal.service.storage.runtime import get_runtime_storage_service
from pkg.sqlalchemy import SQLAlchemy


SOURCE_WORKFLOW_NAME = "SOP 导入验收：商品逐项审核"
MODEL_DISPLAY_NAME = "SOP Import Local Deterministic Model"


def _conversation_item(field: str, answer: str) -> dict[str, Any]:
    return {
        "field": field,
        "stage": "execution_detail_interview",
        "label": field,
        "question": field,
        "answer": answer,
        "status": "answered",
    }


CASES: list[dict[str, Any]] = [
    {
        "key": "文档转 Markdown",
        "name": "SOP导入验收：文档转Markdown",
        "source_text": """目标：把用户上传的 Word 文档转换成 Markdown。\n输入：用户上传的 Word DOCX 文件。\n输出：保留正文、标题和图片引用的 Markdown 文件。\n步骤：\n1. 读取 Word 正文、标题、表格和图片。\n2. 删除页眉页脚，保留正式正文。\n3. 生成 Markdown 文件并保留图片资源。""",
        "answers": {
            "heading_mapping": "Word 标题 1 到 6 分别对应 Markdown 的 # 到 ######。",
            "conversion_library": "使用当前环境已安装的 python-docx。",
            "header_footer_policy": "删除全部 Word 页眉页脚区域，正文保持不变。",
            "image_output_dir": "保存到 Markdown 同级 images/ 目录，并使用相对路径。",
            "output_delivery": "同时返回 Markdown 文本、md 文件和图片清单。",
        },
        "inputs_factory": "word",
    },
    {
        "key": "固定次数循环择优",
        "name": "SOP导入验收：固定循环择优",
        "source_text": """目标：对一个商品主题重复生成候选并选出最高评分结果。\n输入：一个商品主题文本。\n输出：全部候选和最高评分候选。\n步骤：\n1. 循环 5 次，代码生成候选并计算评分。\n2. 代码选择最高评分候选。\n3. 代码整理全部候选和最终结果。""",
        "answers": {},
        "inputs": {"input": "夏季新品短文案"},
    },
    {
        "key": "列表迭代批处理",
        "name": "SOP导入验收：列表迭代批处理",
        "source_text": """目标：逐项规范化订单标签并汇总结果。\n输入：订单对象列表。\n输出：每个订单的规范化记录列表。\n步骤：\n1. 迭代遍历列表，逐项执行代码规范化。\n2. 代码汇总全部规范化结果。""",
        "answers": {},
        "inputs": {"input": [{"order_id": "A-001", "tags": [" 新品 ", "图书"]}, {"order_id": "A-002", "tags": ["推荐"]}]},
    },
]


@contextmanager
def deterministic_compiler(service: SpecToGraphService) -> Iterator[None]:
    """Keep the real constrained stages while removing remote model variance."""
    original_loader = service.language_model_service.load_language_model
    service.language_model_service.load_language_model = (  # type: ignore[method-assign]
        lambda _config: FakeMessagesListChatModel(responses=[])
    )

    def run_stages(supervisor: SpecToGraphSupervisor, _agent: Any, _prompt: str) -> None:
        supervisor._invoke_stages_directly()

    with patch.object(SpecToGraphSupervisor, "_invoke_agent", run_stages):
        try:
            yield
        finally:
            service.language_model_service.load_language_model = original_loader  # type: ignore[method-assign]


def _write_word_fixture(directory: str) -> str:
    image_path = Path(directory) / "fixture.png"
    Image.new("RGB", (32, 32), (40, 90, 200)).save(image_path)
    doc = Document()
    doc.add_heading("验收文档", level=1)
    doc.add_paragraph("正文内容应该保留。")
    doc.add_picture(str(image_path), width=Inches(0.25))
    section = doc.sections[0]
    section.header.paragraphs[0].text = "内部页眉：应删除"
    section.footer.paragraphs[0].text = "内部页脚：应删除"
    doc_path = Path(directory) / "sop-import-acceptance.docx"
    doc.save(doc_path)
    return str(doc_path)


def _find_model_config(db: SQLAlchemy, account: Account) -> UserRuntimeConfig:
    config = (
        db.session.query(UserRuntimeConfig)
        .filter(
            UserRuntimeConfig.account_id == account.id,
            UserRuntimeConfig.config_type == "chat_model",
        )
        .order_by(UserRuntimeConfig.created_at.asc())
        .first()
    )
    if config is None:
        raise RuntimeError("当前账号没有聊天模型配置，无法创建 SOP 预览任务")
    return config


def _run_case(
    service: SpecToGraphService,
    workflow_service: WorkflowService,
    db: SQLAlchemy,
    account: Account,
    model_config: UserRuntimeConfig,
    case: dict[str, Any],
    word_file: dict[str, Any] | None,
) -> dict[str, Any]:
    existing = (
        db.session.query(Workflow)
        .filter(Workflow.account_id == account.id, Workflow.name == case["name"])
        .one_or_none()
    )
    if existing is not None:
        return {
            "key": case["key"],
            "status": "already_exists",
            "workflow_id": str(existing.id),
            "url": f"http://127.0.0.1:52300/space/workflows/{existing.id}",
        }

    payload = {
        "source_text": case["source_text"],
        "input_type": "sop",
    }
    session = service.create_sop_import_session(payload, account)
    session_id = UUID(session["session_id"])
    answers = dict(case.get("answers") or {})
    for _ in range(8):
        if session.get("can_generate_preview"):
            break
        question = session.get("next_question") or {}
        field = str(question.get("field") or "")
        answer = answers.get(field)
        if not answer:
            raise RuntimeError(f"{case['key']} 缺少 SOP 细节回答：{field}")
        session = service.chat_sop_import_session(
            session_id,
            {"message": answer},
            account,
        )
    if not session.get("can_generate_preview"):
        raise RuntimeError(f"{case['key']} 访谈未完成：{session.get('preflight', {}).get('missing_fields')}")

    # Keep the requirement interview deterministic. The model binding is only
    # needed by the graph compiler stage and is attached after rules-based
    # preflight has finished.
    task = db.session.get(SpecToGraphTask, session_id)
    if task is None:
        raise RuntimeError(f"{case['key']} 导入会话不存在")
    request_payload = dict(cast(dict[str, Any], task.request_payload or {}))
    request_payload["model_config"] = {
        "runtime_config_id": str(model_config.id),
        "display_name": MODEL_DISPLAY_NAME,
        "model": model_config.model_name,
    }
    request_payload["preflight_mode"] = ""
    with db.auto_commit():
        task.request_payload = request_payload

    preview = service.create_sop_import_preview(session_id, account)
    preview_task_id = UUID(preview["preview_task"]["task_id"])
    preview_task = service.get_preview_task(preview_task_id, account)
    if preview_task["status"] not in {"completed", "needs_repair"}:
        service.execute_preview_task(preview_task_id)
        preview_task = service.get_preview_task(preview_task_id, account)
    if preview_task["status"] != "completed":
        raise RuntimeError(f"{case['key']} 图预览失败：{preview_task.get('error') or preview_task.get('result')}")

    if case.get("inputs_factory") == "word":
        inputs = {"input": word_file}
    else:
        inputs = dict(case.get("inputs") or {})
    draft_graph = preview_task["result"]["draft_graph"]
    experience = service.run_sop_import_experience(session_id, {"inputs": inputs}, account)
    if experience.get("status") != "succeeded":
        raise RuntimeError(f"{case['key']} 体验运行失败：{experience.get('error')}")

    confirmed = service.confirm_sop_import_session(
        session_id,
        {
            "name": case["name"],
            "description": f"四类 SOP 导入验收：{case['key']}。",
        },
        account,
    )
    workflow_id = UUID(confirmed["workflow_id"])
    event_count = sum(1 for _ in workflow_service.debug_workflow(workflow_id, inputs, account))
    workflow = db.session.get(Workflow, workflow_id)
    if workflow is None or getattr(workflow, "is_debug_passed", False) is not True:
        raise RuntimeError(f"{case['key']} Workflow 调试未通过")
    node_types = sorted({str(node.get("node_type")) for node in workflow.draft_graph.get("nodes", [])})
    return {
        "key": case["key"],
        "status": "passed",
        "session_id": str(session_id),
        "preview_task_id": str(preview_task_id),
        "workflow_id": str(workflow_id),
        "url": f"http://127.0.0.1:52300/space/workflows/{workflow_id}",
        "node_types": node_types,
        "node_count": len(workflow.draft_graph.get("nodes", [])),
        "debug_events": event_count,
        "experience_output": experience.get("output"),
    }


def main() -> None:
    db = injector.get(SQLAlchemy)
    service = injector.get(SpecToGraphService)
    workflow_service = injector.get(WorkflowService)
    previous_provider = app.config.get("BABEL_AGENT_OS_TASK_PROVIDER")
    app.config["BABEL_AGENT_OS_TASK_PROVIDER"] = "local"
    with app.app_context():
        source = db.session.query(Workflow).filter(Workflow.name == SOURCE_WORKFLOW_NAME).one_or_none()
        if source is None:
            raise RuntimeError(f"找不到当前项目基准工作流：{SOURCE_WORKFLOW_NAME}")
        account = db.session.get(Account, source.account_id)
        if account is None:
            raise RuntimeError("找不到基准工作流所属账号")
        model_config = _find_model_config(db, account)
        with tempfile.TemporaryDirectory(prefix="sop-import-acceptance-") as directory:
            word_path = _write_word_fixture(directory)
            word_key = "sop-import-acceptance/fixture.docx"
            get_runtime_storage_service().put_file(word_key, word_path, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
            word_file = {"id": "sop-import-acceptance-fixture", "key": word_key, "name": "fixture.docx"}
            with deterministic_compiler(service):
                results = [
                    _run_case(service, workflow_service, db, account, model_config, case, word_file)
                    for case in CASES
                ]
        print("\n".join(str(item) for item in results))
    if previous_provider is None:
        app.config.pop("BABEL_AGENT_OS_TASK_PROVIDER", None)
    else:
        app.config["BABEL_AGENT_OS_TASK_PROVIDER"] = previous_provider


if __name__ == "__main__":
    main()
