#!/usr/bin/env python
# pyright: reportCallIssue=false, reportArgumentType=false, reportAttributeAccessIssue=false, reportReturnType=false
# -*- coding: utf-8 -*-
"""Durable Code-first project flow for AgentOS Spec-to-Graph."""

from __future__ import annotations

import secrets
import json
import shutil
import time
from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from injector import inject
from flask import current_app
from deepagents import create_deep_agent
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import HumanMessage
from langchain_core.output_parsers import JsonOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.tools import tool
from pydantic import BaseModel, Field

from internal.core.agentos.code_first_project import (
    CodeFirstProjectError,
    SYSTEM_ACCEPTANCE_CONTRACT_VERSION,
    append_project_feedback,
    build_contract,
    ensure_project_context,
    execute_project,
    materialize_project,
    read_project_files,
    render_demo_html,
    restore_project_baseline,
    restore_project_snapshot,
    run_quality_gate,
    run_system_acceptance,
    workflow_code_from_project,
    write_project_file,
)
from internal.core.agentos.spec_to_graph_supervisor import run_autonomous_subagent
from internal.entity.workflow_entity import DEFAULT_WORKFLOW_CONFIG, WorkflowStatus
from internal.exception import ForbiddenException, NotFoundException, ValidateErrorException
from internal.lib.id_generator import uuid7
from internal.model import Account, SolutionAsset, SolutionAssetVersion, SpecToGraphTask, UserRuntimeConfig, Workflow, WorkflowGraphVersion
from internal.service.language_model_service import LanguageModelService
from internal.service.file_artifact_service import FileArtifactService
from internal.service.user_configuration_service import UserConfigurationService
from pkg.sqlalchemy import SQLAlchemy


class CodeInterviewQuestion(BaseModel):
    """One user-visible question authored by the constrained interview agent."""

    field: str = Field(description="goal、input_source、expected_output、key_steps、rules_and_boundaries 或 acceptance")
    header: str = Field(description="4 到 8 个字的中文标签")
    question: str = Field(description="只问当前最重要的一个缺口")
    rationale: str = Field(description="该问题为什么影响代码实现")
    options: list[str] = Field(default_factory=list, description="2 到 4 个简短引导项，最后一项允许自由描述")


class CodeInterviewPlan(BaseModel):
    """Structured, auditable output of CodeInterviewSubAgent."""

    goal: str = ""
    input_source: str = ""
    expected_output: str = ""
    key_steps: list[str] = Field(default_factory=list)
    question: CodeInterviewQuestion | None = None
    open_questions: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    complexity: str = Field(default="normal", description="simple、normal、complex 或 high")
    target_question_count: int = Field(default=7, description="本项目建议的总访谈问题数，必须在 5 到 15 之间")
    complete: bool = False


@inject
@dataclass
class CodeFirstProjectService:
    """Owns a long-lived lightweight code project before graph assetization.

    ``SpecToGraphTask`` is intentionally reused as the database project record.
    Its JSON checkpoint is the durable timeline and file snapshot; workspace
    files are a materialized execution copy, never the only source of truth.
    """

    db: SQLAlchemy
    language_model_service: LanguageModelService
    user_configuration_service: UserConfigurationService
    file_artifact_service: FileArtifactService

    def create_project(self, data: dict[str, Any], account: Account) -> dict[str, Any]:
        """Create a durable requirement conversation, not code immediately.

        Code-first means that confirmed requirements become the source for code;
        it never means skipping the Spec-to-Graph clarification interview.
        """
        contract = build_contract(data)
        task = SpecToGraphTask(
            id=uuid7(),
            account_id=account.id,
            status="clarifying",
            current_step="clarification_1",
            request_payload={
                "requirement": contract.requirement,
                "name": contract.name,
                "schema": data.get("schema") if isinstance(data.get("schema"), dict) else {},
                "model_config": data.get("model_config") if isinstance(data.get("model_config"), dict) else {},
                "entrypoint": "code_first",
            },
            checkpoint={},
            progress={},
            result={},
        )
        timeline = [self._event("project_created", {"requirement": contract.requirement})]
        state = {
            "contract": contract.as_dict(),
            "initial_requirement": contract.requirement,
            "workspace": "",
            "files": {},
            "demo_token": "",
            "last_run": {},
            "confirmed_workflow_id": "",
            "timeline": timeline,
            "clarification": {
                "mode": "deepagent",
                "questions": [],
                "answers": [],
                "open_questions": [],
                "current_index": 0,
                "recognized": {},
                "runtime": {},
                "question_budget": 0,
                "complexity": "",
            },
            "conversation": [self._message("user", "requirement", contract.requirement)],
        }
        self._plan_next_interview_question(state, task.request_payload, account)
        checkpoint = {"code_first": state}
        with self.db.auto_commit():
            task.checkpoint = checkpoint
            clarification = self._clarification(state)
            task.progress = {
                "current_step": task.current_step,
                "clarification": {"answered": 0, "total": self._question_budget(clarification), "runtime": clarification.get("runtime", {})},
            }
            self.db.session.add(task)
            self._ensure_project_asset(task, account, stage="clarification_started")
        return self._dump_project(task, account, include_files=True)

    def send_project_message(self, project_id: UUID, data: dict[str, Any], account: Account) -> dict[str, Any]:
        """Save one interview answer and generate only after the interview closes."""
        task = self._get_project(project_id, account)
        if str(task.status) != "clarifying":
            raise ValidateErrorException("需求澄清已结束，请在 HTML 页面测试或提交修改反馈")
        answer = str(data.get("message") or "").strip()
        if not answer:
            raise ValidateErrorException("请回答当前问题")
        state = self._state(task)
        clarification = self._clarification(state)
        questions = clarification["questions"]
        current_index = clarification["current_index"]
        if current_index >= len(questions):
            raise ValidateErrorException("访谈计划尚未返回下一轮问题，请刷新后重试")

        question = questions[current_index]
        self._conversation(state).append(
            self._message("user", "clarification_answer", answer, {"field": question["field"], "question_id": question["id"]})
        )
        clarification["answers"].append({"question_id": question["id"], "field": question["field"], "question": question["question"], "answer": answer})
        clarification["current_index"] = current_index + 1
        state["timeline"].append(self._event("clarification_answered", {"field": question["field"], "answer": answer}))

        if clarification.get("mode") == "deepagent":
            self._plan_next_interview_question(state, dict(task.request_payload or {}), account)
            clarification = self._clarification(state)
            if len(clarification["questions"]) > clarification["current_index"]:
                with self.db.auto_commit():
                    task.current_step = f"clarification_{clarification['current_index'] + 1}"
                    task.checkpoint = self._checkpoint(state)
                    task.progress = {
                        "current_step": task.current_step,
                        "clarification": {
                            "answered": clarification["current_index"],
                            "total": self._question_budget(clarification),
                            "runtime": clarification.get("runtime", {}),
                        },
                    }
                    task.updated_at = datetime.now()
                return self._dump_project(task, account, include_files=True)
            if not clarification.get("complete"):
                raise ValidateErrorException("InterviewSubAgent 未返回有效下一问，已保留本轮回答，请刷新后重试")
            self._conversation(state).append(
                self._message("assistant", "clarification_complete", "需求已确认，正在生成代码、测试和 HTML 试运行页。", {"answered": clarification["current_index"], "runtime": clarification.get("runtime", {})})
            )
            return self._generate_code_project(task, state, account)

        # The explicit no-model/error fallback still needs to preserve the
        # same multi-turn contract.  It deliberately adds one question only
        # after each answer, so the persisted transcript remains usable and
        # never masquerades as an autonomous interview.
        if clarification.get("mode") == "rule_based_fallback" and clarification["current_index"] < self._question_budget(clarification):
            self._append_rule_based_question(
                state,
                str(clarification.get("runtime", {}).get("reason") or "no_chat_model"),
            )
            clarification = self._clarification(state)
            questions = clarification["questions"]

        if clarification["current_index"] < len(questions):
            next_index = clarification["current_index"]
            self._conversation(state).append(self._clarification_message(questions[next_index], next_index + 1, self._question_budget(clarification), state))
            with self.db.auto_commit():
                task.current_step = f"clarification_{next_index + 1}"
                task.checkpoint = self._checkpoint(state)
                task.progress = {"current_step": task.current_step, "clarification": {"answered": next_index, "total": self._question_budget(clarification), "runtime": clarification.get("runtime", {})}}
                task.updated_at = datetime.now()
            return self._dump_project(task, account, include_files=True)

        self._conversation(state).append(
            self._message("assistant", "clarification_complete", "需求已确认，正在生成代码、测试和 HTML 试运行页。", {"answered": len(questions)})
        )
        return self._generate_code_project(task, state, account)

    def _generate_code_project(self, task: SpecToGraphTask, state: dict[str, Any], account: Account) -> dict[str, Any]:
        """Materialize the code project from the confirmed conversation only."""
        clarification = self._clarification(state)
        confirmed_requirement = self._confirmed_requirement(state)
        request_payload = dict(task.request_payload or {})
        contract = build_contract({
            "name": request_payload.get("name") or state.get("contract", {}).get("name"),
            "requirement": confirmed_requirement,
            "schema": request_payload.get("schema") if isinstance(request_payload.get("schema"), dict) else {},
        })
        workspace = self._workspace_for(account.id, task.id)
        files = materialize_project(workspace, contract)
        agent_trace = self._run_coding_agent(workspace, contract.as_dict(), request_payload, account)
        system_validation = dict(agent_trace.get("system_validation") or run_system_acceptance(workspace, contract.as_dict()))
        quality = dict(system_validation.get("quality_gate") or run_quality_gate(workspace))
        if not system_validation["passed"]:
            files = restore_project_baseline(workspace, contract)
            system_validation = run_system_acceptance(workspace, contract.as_dict())
            quality = dict(system_validation["quality_gate"])
            agent_trace["fallback_restored"] = True

        state.update({
            "contract": contract.as_dict(),
            "workspace": str(workspace),
            "files": read_project_files(workspace),
            "demo_token": secrets.token_urlsafe(24),
            "system_validation": system_validation,
        })
        state["timeline"].append(self._event("clarification_completed", {"answers": clarification["answers"]}))
        state["timeline"].append(self._event("code_generated", {"generator": agent_trace["runtime"], "files": sorted(files), "trace": agent_trace}))
        state["timeline"].append(self._event("quality_gate", quality))
        state["timeline"].append(self._event("system_acceptance", system_validation))
        self._conversation(state).append(
            self._message(
                "assistant",
                "code_generated",
                "代码、单测和验收样例已通过系统验证，可以开始用户试运行。" if system_validation["passed"] else "系统验收未通过，当前代码不会开放给用户试运行。",
                {"quality_gate": quality, "system_validation": system_validation, "agent_trace": agent_trace},
            )
        )
        with self.db.auto_commit():
            asset = self._ensure_project_asset(task, account, stage="clarification_started")
            self._append_asset_version(task, state, asset, stage="code_and_tests_ready", quality=quality)
            task.status = "html_ready" if system_validation["passed"] else "needs_repair"
            task.current_step = "html_demo" if system_validation["passed"] else "repair"
            task.request_payload = {**request_payload, "requirement": confirmed_requirement}
            task.checkpoint = self._checkpoint(state)
            task.progress = {
                "quality_gate": quality, "system_validation": system_validation,
                "current_step": task.current_step,
                "clarification": {"answered": len(clarification["questions"]), "total": len(clarification["questions"])},
            }
            task.updated_at = datetime.now()
        return self._dump_project(task, account, include_files=True)

    def get_project(self, project_id: UUID, account: Account) -> dict[str, Any]:
        task = self._get_project(project_id, account)
        # Backfill projects created before project assets were introduced. The
        # task checkpoint remains the source of truth; this only gives users a
        # durable, navigable asset record for the same project.
        if not self._state(task).get("asset_id"):
            with self.db.auto_commit():
                self._ensure_project_asset(task, account, stage="asset_backfilled")
        # A newly created code-first project is intentionally still in the
        # clarification interview.  Do not run the legacy system-acceptance
        # migration before the interview has produced a workspace; that
        # migration is potentially expensive and used to make the detail page
        # time out immediately after project creation.
        if str(task.status) == "clarifying":
            return self._dump_project(task, account, include_files=True)
        validation = self._state(task).get("system_validation")
        if not isinstance(validation, dict) or validation.get("contract_version") != SYSTEM_ACCEPTANCE_CONTRACT_VERSION:
            self._backfill_system_validation(task, account)
        return self._dump_project(task, account, include_files=True)

    def _backfill_system_validation(self, task: SpecToGraphTask, account: Account) -> None:
        """Upgrade legacy projects before exposing them to the native test page."""

        state = self._state(task)
        workspace = self._workspace_from_state(task, state)
        persisted_requirement = str(
            dict(task.request_payload or {}).get("requirement")
            or state.get("contract", {}).get("requirement")
            or ""
        )
        contract = build_contract({"name": state.get("contract", {}).get("name"), "requirement": persisted_requirement})
        ensure_project_context(workspace, contract)
        existing_validation = run_system_acceptance(workspace, contract.as_dict())
        if existing_validation.get("output_validation", {}).get("errors"):
            # A legacy demo can be valid Python/JSON while using an obsolete
            # result shape. Restore the deterministic project baseline first:
            # it preserves project memory while immediately matching the fixed
            # native HTML contract, without waiting on a remote coding model.
            restore_project_baseline(workspace, contract)
            validation = run_system_acceptance(workspace, contract.as_dict())
            trace = {
                "runtime": "deterministic_contract_migration",
                "status": "completed" if validation["passed"] else "needs_repair",
                "reason": "legacy_output_contract",
                "system_validation": validation,
            }
        else:
            trace = self._run_coding_agent(
                workspace,
                contract.as_dict(),
                dict(task.request_payload or {}),
                account,
                repair_context={"reason": "legacy_project_requires_system_acceptance", "last_run": state.get("last_run") or {}},
            )
            validation = dict(trace.get("system_validation") or existing_validation)
        if not validation["passed"]:
            restore_project_baseline(workspace, contract)
            validation = run_system_acceptance(workspace, contract.as_dict())
            trace["fallback_restored"] = True
        quality = dict(validation["quality_gate"])
        state.update({
            "contract": contract.as_dict(),
            "files": read_project_files(workspace),
            "last_run": {},
            "system_validation": validation,
        })
        state["timeline"].append(self._event("system_acceptance_backfilled", {"system_validation": validation, "trace": trace}))
        self._conversation(state).append(
            self._message(
                "assistant",
                "system_validation_backfilled",
                "已为历史项目补做系统验收并恢复可执行 CLI 入口；通过后才开放用户试运行。" if validation["passed"] else "历史项目的系统验收未通过，当前不会开放用户试运行。",
                {"system_validation": validation, "agent_trace": trace},
            )
        )
        with self.db.auto_commit():
            asset = self._ensure_project_asset(task, account, stage="project_asset_ready")
            self._append_asset_version(task, state, asset, stage="system_acceptance_backfilled", quality=quality)
            task.status = "html_ready" if validation["passed"] else "needs_repair"
            task.current_step = "html_demo" if validation["passed"] else "repair"
            task.progress = {"quality_gate": quality, "system_validation": validation, "current_step": task.current_step}
            task.checkpoint = self._checkpoint(state)
            task.updated_at = datetime.now()

    def get_demo_html(self, project_id: UUID, token: str, api_prefix: str = "") -> str:
        task = self._get_demo_project(project_id, token)
        state = self._state(task)
        contract = state.get("contract") or {}
        prefix = self._normalize_demo_api_prefix(api_prefix)
        return render_demo_html(
            contract,
            f"{prefix}/agentos/code-projects/{task.id}/demo/execute?token={token}",
            f"{prefix}/agentos/code-projects/{task.id}/demo/feedback?token={token}",
        )

    def execute_demo(self, project_id: UUID, token: str, data: dict[str, Any]) -> dict[str, Any]:
        task = self._get_demo_project(project_id, token)
        raw_inputs = data.get("inputs")
        inputs: dict[str, Any] = raw_inputs if isinstance(raw_inputs, dict) else {}
        state = self._state(task)
        workspace = self._workspace_from_state(task, state)
        system_validation = dict(state.get("system_validation") or run_system_acceptance(workspace, state.get("contract") or {}))
        quality = dict(system_validation.get("quality_gate") or run_quality_gate(workspace))
        if not system_validation["passed"]:
            raise ValidateErrorException("代码尚未通过自动测试，请先提交反馈并修复")
        started_at = datetime.now()
        try:
            account = self._account_for_task(task)
            output_directory = self._demo_output_directory(account, task)
            output = execute_project(workspace, {**inputs, "__file_output_dir": str(output_directory)})
            output = self._publish_demo_file_output(output, account, task, output_directory)
            run = {"status": "succeeded", "inputs": inputs, "output": output, "error": "", "ran_at": started_at.isoformat()}
        except CodeFirstProjectError as exc:
            run = {"status": "failed", "inputs": inputs, "output": {}, "error": str(exc), "ran_at": started_at.isoformat()}
        state["last_run"] = run
        state["files"] = read_project_files(workspace)
        state["timeline"].append(self._event("html_demo_run", run))
        self._conversation(state).extend(
            [
                self._message("user", "demo_input", "提交一次试运行输入。", {"inputs": inputs}),
                self._message(
                    "assistant",
                    "demo_output",
                    "试运行完成。" if run["status"] == "succeeded" else "试运行失败。",
                    {"output": run["output"], "error": run["error"], "status": run["status"]},
                ),
            ]
        )
        with self.db.auto_commit():
            asset = self._ensure_project_asset(task, self._account_for_task(task), stage="project_asset_ready")
            self._append_asset_version(task, state, asset, stage="html_demo_run", quality=quality)
            task.checkpoint = self._checkpoint(state)
            task.status = "ready_to_confirm" if run["status"] == "succeeded" else "needs_repair"
            task.current_step = "confirm" if run["status"] == "succeeded" else "repair"
            task.progress = {"quality_gate": quality, "system_validation": system_validation, "last_run": run}
            task.updated_at = datetime.now()
        return run

    def submit_feedback(self, project_id: UUID, token: str, data: dict[str, Any]) -> dict[str, Any]:
        task = self._get_demo_project(project_id, token)
        feedback = str(data.get("feedback") or "").strip()
        if not feedback:
            raise ValidateErrorException("请填写要修改的功能反馈")
        state = self._state(task)
        workspace = self._workspace_from_state(task, state)
        evidence = dict(state.get("last_run") or {"status": "not_run", "inputs": {}, "output": {}, "error": ""})
        files_before_repair = read_project_files(workspace)
        append_project_feedback(workspace, feedback, evidence)
        # Rebuild the contract from the persisted confirmed requirement rather
        # than from the old coarse kind. This lets projects created before a
        # richer contract existed recover without discarding their workspace.
        confirmed_requirement = str(dict(task.request_payload or {}).get("requirement") or state["contract"].get("requirement") or "")
        contract = build_contract({
            "name": state["contract"].get("name"),
            "requirement": confirmed_requirement,
        })
        agent_trace = self._run_coding_agent(
            workspace,
            contract.as_dict(),
            dict(task.request_payload or {}),
            self._account_for_task(task),
            repair_context={"feedback": feedback, "last_run": evidence},
        )
        system_validation = dict(agent_trace.get("system_validation") or run_system_acceptance(workspace, contract.as_dict()))
        quality = dict(system_validation.get("quality_gate") or run_quality_gate(workspace))
        files_after_repair = read_project_files(workspace)
        changed_files = sorted(
            path for path in {"app.py", "tests/test_app.py", "AGENTS.md"}
            if files_before_repair.get(path) != files_after_repair.get(path)
        )
        repair_applied = bool(changed_files) and bool(system_validation["passed"])
        agent_trace.update({"changed_files": changed_files, "repair_applied": repair_applied})
        if not system_validation["passed"]:
            restore_project_baseline(workspace, contract)
            system_validation = run_system_acceptance(workspace, contract.as_dict())
            quality = dict(system_validation["quality_gate"])
            agent_trace["fallback_restored"] = True
            repair_applied = False
        state.update({"contract": contract.as_dict(), "files": read_project_files(workspace), "last_run": {}, "system_validation": system_validation})
        state["timeline"].append(self._event("user_feedback", {"feedback": feedback, "test_evidence": evidence}))
        self._conversation(state).append(
            self._message("user", "feedback", f"试运行反馈：{feedback}\n\n本轮测试证据已附带（输入、输出或错误日志）。", {"feedback": feedback, "test_evidence": evidence})
        )
        with self.db.auto_commit():
            asset = self._ensure_project_asset(task, self._account_for_task(task), stage="project_asset_ready")
            if repair_applied:
                version_number = self._next_asset_version_number(asset)
                state["last_repair"] = {"status": "completed", "version_number": version_number, "changed_files": changed_files}
                state["timeline"].append(self._event("code_repaired", {
                    "generator": agent_trace["runtime"], "version_number": version_number, "changed_files": changed_files,
                    "quality_gate": quality, "system_validation": system_validation, "trace": agent_trace,
                }))
                self._conversation(state).append(self._message(
                    "assistant",
                    "code_repaired",
                    f"代码已修改完成，已保存为 V{version_number}，并通过系统验证。可以继续在试运行中确认结果。",
                    {"version_number": version_number, "changed_files": changed_files, "quality_gate": quality, "system_validation": system_validation, "agent_trace": agent_trace},
                ))
                self._append_asset_version(task, state, asset, stage="feedback_repaired", quality=quality)
            else:
                state["last_repair"] = {"status": "no_change", "version_number": 0, "changed_files": changed_files}
                state["timeline"].append(self._event("code_repair_not_applied", {"trace": agent_trace, "changed_files": changed_files}))
                self._conversation(state).append(self._message(
                    "assistant",
                    "code_repair_not_applied",
                    "本轮反馈已保存，但未检测到可验证的代码改动，因此没有生成新版本。",
                    {"changed_files": changed_files, "quality_gate": quality, "system_validation": system_validation, "agent_trace": agent_trace},
                ))
            task.request_payload = {**dict(task.request_payload or {}), "requirement": contract.requirement}
            task.checkpoint = self._checkpoint(state)
            task.status = "html_ready" if system_validation["passed"] else "needs_repair"
            task.current_step = "html_demo" if system_validation["passed"] else "repair"
            task.progress = {"quality_gate": quality, "system_validation": system_validation, "current_step": task.current_step}
            task.updated_at = datetime.now()
        return self._dump_project(task, None, include_files=False)

    def confirm_project(self, project_id: UUID, account: Account, data: dict[str, Any]) -> dict[str, Any]:
        task = self._get_project(project_id, account)
        state = self._state(task)
        last_run = state.get("last_run") or {}
        if last_run.get("status") != "succeeded":
            raise ValidateErrorException("请先在固定 HTML 页面完成一次成功试运行")
        existing_workflow_id = state.get("confirmed_workflow_id")
        if existing_workflow_id:
            return {
                "workflow_id": existing_workflow_id,
                "asset_id": str(state.get("asset_id") or ""),
                "project_id": str(task.id),
                "status": "confirmed",
            }
        workspace = self._workspace_from_state(task, state)
        system_validation = dict(state.get("system_validation") or run_system_acceptance(workspace, state.get("contract") or {}))
        quality = dict(system_validation.get("quality_gate") or run_quality_gate(workspace))
        if not system_validation["passed"]:
            raise ValidateErrorException("代码回归测试未通过，不能编译 Workflow")
        app_source = read_project_files(workspace).get("app.py", "")
        try:
            code = workflow_code_from_project(app_source)
        except CodeFirstProjectError as exc:
            raise ValidateErrorException(str(exc)) from exc

        graph = self._build_workflow_graph(code, state["contract"])
        workflow_id = uuid7()
        name = str(data.get("name") or state["contract"].get("name") or "代码项目工作流")[:50]
        workflow = Workflow(
            id=workflow_id,
            account_id=account.id,
            name=name,
            tool_call_name=f"code_project_{str(task.id).replace('-', '')[:16]}",
            icon="🤖",
            description=str(state["contract"].get("requirement") or "")[:1024],
            graph=DEFAULT_WORKFLOW_CONFIG["graph"],
            draft_graph=graph,
            is_debug_passed=True,
            status=WorkflowStatus.DRAFT,
        )
        asset = self._ensure_project_asset(task, account, stage="project_asset_ready")
        asset.name = name
        asset.asset_type = "workflow"
        asset.workflow_id = workflow_id
        asset.description = workflow.description
        asset.asset_metadata = {**dict(asset.asset_metadata or {}), "phase": "workflow_compiled", "html_verified": True}
        state["files"] = read_project_files(workspace)
        state["timeline"].append(self._event("workflow_compiled", {"workflow_id": str(workflow_id)}))
        self._conversation(state).append(
            self._message(
                "assistant",
                "workflow_compiled",
                "已将通过试运行的代码保存为 Workflow 初始版本。",
                {"workflow_id": str(workflow_id)},
            )
        )
        version = self._append_asset_version(
            task, state, asset, stage="workflow_compiled", quality=quality, workflow_id=workflow_id, graph=graph,
        )
        graph_version = WorkflowGraphVersion(
            account_id=account.id, workflow_id=workflow_id, version_number=self._next_graph_version_number(workflow_id), source="code_first",
            commit_message="Code-first HTML 试运行确认后生成", change_summary=version.change_summary,
            diff={"added_nodes": graph["nodes"], "deleted_nodes": [], "updated_nodes": [], "added_edges": graph["edges"], "deleted_edges": [], "updated_edges": []},
            graph=graph, tags=["code-first", "html-verified"], related_context={"project_id": str(task.id), "solution_asset_id": str(asset.id)}, created_by=account.id,
        )
        state["confirmed_workflow_id"] = str(workflow_id)
        with self.db.auto_commit():
            self.db.session.add_all([workflow, graph_version])
            task.status = "confirmed"
            task.current_step = "completed"
            task.result = {"workflow_id": str(workflow_id), "asset_id": str(asset.id), "version_id": str(version.id)}
            task.checkpoint = self._checkpoint(state)
            task.updated_at = datetime.now()
        return {"workflow_id": str(workflow_id), "asset_id": str(asset.id), "version_id": str(version.id), "project_id": str(task.id), "draft_graph": graph}

    def _get_project(self, project_id: UUID, account: Account) -> SpecToGraphTask:
        task = self.db.session.query(SpecToGraphTask).filter(SpecToGraphTask.id == project_id, SpecToGraphTask.account_id == account.id).one_or_none()
        if not task or "code_first" not in dict(task.checkpoint or {}):
            raise NotFoundException("代码项目不存在或无权访问")
        return task

    def _account_for_task(self, task: SpecToGraphTask) -> Account:
        account = self.db.session.query(Account).filter(Account.id == task.account_id).one_or_none()
        if not account:
            raise NotFoundException("代码项目所属用户不存在")
        return account

    def _get_demo_project(self, project_id: UUID, token: str) -> SpecToGraphTask:
        task = self.db.session.query(SpecToGraphTask).filter(SpecToGraphTask.id == project_id).one_or_none()
        if not task or "code_first" not in dict(task.checkpoint or {}):
            raise NotFoundException("代码项目不存在")
        if not token or not secrets.compare_digest(str(self._state(task).get("demo_token") or ""), token):
            raise ForbiddenException("试运行链接已失效")
        return task

    @staticmethod
    def _state(task: SpecToGraphTask) -> dict[str, Any]:
        # Work on an isolated value. Mutating SQLAlchemy's nested JSON value
        # first makes later assignment compare equal and can lose a turn.
        state = deepcopy(dict(task.checkpoint or {}).get("code_first") or {})
        if not state:
            raise NotFoundException("代码项目状态不存在")
        state.setdefault("timeline", [])
        return state

    @staticmethod
    def _checkpoint(state: dict[str, Any]) -> dict[str, Any]:
        """Assign a new JSON value so nested conversation changes are persisted."""
        return {"code_first": deepcopy(state)}

    @staticmethod
    def _conversation(state: dict[str, Any]) -> list[dict[str, Any]]:
        conversation = state.get("conversation")
        if not isinstance(conversation, list):
            conversation = []
            state["conversation"] = conversation
        return conversation

    @staticmethod
    def _clarification(state: dict[str, Any]) -> dict[str, Any]:
        clarification = state.get("clarification")
        if not isinstance(clarification, dict):
            clarification = {"questions": [], "answers": [], "current_index": 0}
            state["clarification"] = clarification
        clarification.setdefault("questions", [])
        clarification.setdefault("answers", [])
        clarification.setdefault("open_questions", [])
        clarification.setdefault("recognized", {})
        if "mode" not in clarification:
            # Records created before the model-driven interview existed must
            # never be rendered as if they were DeepAgent decisions.
            clarification["mode"] = "legacy_static"
            clarification.setdefault("runtime", {"runtime": "legacy_static", "status": "legacy"})
        clarification.setdefault("runtime", {})
        clarification.setdefault("question_budget", 5)
        clarification.setdefault("complexity", "")
        clarification.setdefault("current_index", 0)
        return clarification

    @staticmethod
    def _question_budget(clarification: dict[str, Any]) -> int:
        """Return a durable 5–15 interview budget, defaulting legacy data to 5."""
        try:
            return min(max(int(clarification.get("question_budget") or 5), 5), 15)
        except (TypeError, ValueError):
            return 5

    def _plan_next_interview_question(self, state: dict[str, Any], request_payload: dict[str, Any], account: Account) -> None:
        """Run the real constrained InterviewSubAgent, or record an explicit fallback."""
        clarification = self._clarification(state)
        questions = clarification["questions"]
        budget = self._question_budget(clarification)
        if len(questions) >= budget and len(clarification["answers"]) >= budget:
            clarification["complete"] = True
            return
        raw_model_config = request_payload.get("model_config")
        model_config = raw_model_config if isinstance(raw_model_config, dict) else {}
        selected_id = str(model_config.get("runtime_config_id") or model_config.get("config_id") or "")
        query = self.db.session.query(UserRuntimeConfig).filter(
            UserRuntimeConfig.account_id == account.id,
            UserRuntimeConfig.config_type == "chat_model",
        )
        try:
            runtime_config = query.filter(UserRuntimeConfig.id == UUID(selected_id)).one_or_none() if selected_id else query.order_by(UserRuntimeConfig.updated_at.desc(), UserRuntimeConfig.created_at.desc()).first()
        except ValueError:
            runtime_config = None
        if runtime_config is None:
            self._append_rule_based_question(state, "no_chat_model")
            return
        started_at = time.perf_counter()
        try:
            model = self.language_model_service.load_language_model({
                "runtime_config_id": str(runtime_config.id), "account_id": str(account.id),
                "display_name": runtime_config.display_name, "model": runtime_config.model_name,
                "provider_style": (runtime_config.extra or {}).get("provider_style", "openai"), "parameters": {},
            })
            if not isinstance(model, BaseChatModel):
                raise ValidateErrorException("当前模型不支持结构化访谈")
            prompt = ChatPromptTemplate.from_messages([
                ("system", """你是 AgentOS Code-first 的受限 InterviewSubAgent。你只负责理解当前项目需求并形成下一轮访谈计划；禁止生成代码、编译 Workflow、调用业务工具、提交资产或把猜测当作用户确认。\n\n代码生成与试运行默认固定使用 Python 3.12。除非用户明确要求其他语言/运行环境，或 Python 确实无法实现已确认的需求，否则绝对不要询问、确认或列举 Python、Node.js、操作系统、部署环境等运行时选项；把 Python 作为已确认系统默认。\n\n基于原始需求和完整对话，提取用户明确表达的 goal、input_source、expected_output、key_steps；不确定就留空。首轮必须评估 complexity（simple/normal/complex/high）并给出 target_question_count：简单需求 5–6，普通需求 7–10，复杂需求 11–15，总数必须在 5–15。后续沿用已锁定的目标总轮数。每轮最多只提出一个最有价值的问题。question 需要说明当前缺口，rationale 说明它为何影响代码实现，options 给 2-4 个简短可点选方向，最后一项允许用户自由描述。回答数未达到目标总轮数前，complete 必须为 false 且提供 question；达到目标后，只有 goal、input_source、expected_output、key_steps 已明确且不存在阻断待定项时 complete 才能为 true。"""),
                ("human", "原始需求：{requirement}\n\n已保存对话：\n{conversation}\n\n当前已确认：{recognized}\n当前待定：{open_questions}\n当前已回答轮数：{turn_count}\n已锁定的总访谈轮数：{question_budget}\n\n若当前已回答轮数为 0，必须提出一条确认或补充问题，不能直接 complete。"),
            ])
            prompt_input = {
                "requirement": state.get("initial_requirement", ""),
                "conversation": json.dumps(self._conversation(state), ensure_ascii=False),
                "recognized": json.dumps(clarification.get("recognized", {}), ensure_ascii=False),
                "open_questions": json.dumps(clarification.get("open_questions", []), ensure_ascii=False),
                "turn_count": len(clarification["answers"]),
                "question_budget": clarification.get("question_budget") or "请你在本轮规划",
            }

            def run_structured() -> CodeInterviewPlan:
                structured_model = model.with_structured_output(CodeInterviewPlan)
                try:
                    parsed: object = (prompt | structured_model).invoke(prompt_input)
                except Exception:
                    parser = JsonOutputParser(pydantic_object=CodeInterviewPlan)
                    fallback_prompt = ChatPromptTemplate.from_messages([
                        *prompt.messages,
                        ("system", "只返回合法 JSON，不要使用 Markdown 代码块。\n{format_instructions}"),
                    ]).partial(format_instructions=parser.get_format_instructions())
                    parsed = (fallback_prompt | model | parser).invoke(prompt_input)
                return parsed if isinstance(parsed, CodeInterviewPlan) else CodeInterviewPlan.model_validate(parsed)

            plan, runtime = run_autonomous_subagent(
                model=model,
                name="InterviewSubAgent",
                description="理解代码项目需求、识别未确认事实并生成一条动态追问。",
                system_prompt="你是 Code-first 访谈 Supervisor。必须调用 InterviewSubAgent 并等待结构化结果；不得自行回答、生成代码或调用其他分支。",
                user_prompt=json.dumps({"objective": "形成代码项目的下一轮访谈计划", "turn_count": len(clarification["answers"])}, ensure_ascii=False),
                runner=run_structured,
            )
            clarification["mode"] = "deepagent"
            clarification["runtime"] = {**runtime, "model": runtime_config.model_name, "display_name": runtime_config.display_name, "duration_ms": max(round((time.perf_counter() - started_at) * 1000), 1)}
            if not clarification.get("question_budget"):
                clarification["question_budget"] = min(max(plan.target_question_count, 5), 15)
                clarification["complexity"] = plan.complexity.strip()[:24]
            budget = self._question_budget(clarification)
            clarification["recognized"] = {
                "goal": plan.goal.strip()[:300], "input_source": plan.input_source.strip()[:300],
                "expected_output": plan.expected_output.strip()[:300], "key_steps": [item.strip()[:160] for item in plan.key_steps if item.strip()][:8],
            }
            clarification["open_questions"] = [item.strip()[:300] for item in plan.open_questions if item.strip()][:5]
            clarification["complete"] = bool(plan.complete) and len(clarification["answers"]) >= budget
            state["timeline"].append(self._event("interview_plan", {"runtime": clarification["runtime"], "recognized": clarification["recognized"], "open_questions": clarification["open_questions"], "complexity": clarification.get("complexity"), "question_budget": budget}))
            if plan.question and not clarification["complete"] and len(questions) < budget:
                question = plan.question
                allowed_fields = {"goal", "input_source", "expected_output", "key_steps", "rules_and_boundaries", "acceptance"}
                if question.field not in allowed_fields:
                    raise ValidateErrorException("InterviewSubAgent 返回了不支持的访谈字段")
                item = {"id": f"q{len(questions) + 1}", "field": question.field, "header": question.header.strip()[:24] or "需求澄清", "question": question.question.strip()[:600], "reason": question.rationale.strip()[:300], "options": [value.strip()[:80] for value in question.options if value.strip()][:4], "requirement_context": str(state.get("initial_requirement", ""))[:240]}
                questions.append(item)
                self._conversation(state).append(self._clarification_message(item, len(questions), budget, state))
            elif not clarification["complete"]:
                self._append_rule_based_question(state, "invalid_interview_plan")
        except Exception as exc:
            self._append_rule_based_question(state, f"{type(exc).__name__}: {str(exc)[:200]}")

    def _append_rule_based_question(self, state: dict[str, Any], reason: str) -> None:
        clarification = self._clarification(state)
        clarification["mode"] = "rule_based_fallback"
        clarification["runtime"] = {"runtime": "rule_based_fallback", "status": "fallback", "reason": reason}
        questions = clarification["questions"]
        clarification.setdefault("question_budget", 5)
        budget = self._question_budget(clarification)
        if len(questions) >= budget:
            clarification["complete"] = True
            return
        templates = self._clarification_questions(str(state.get("initial_requirement", "")))
        template = templates[min(len(questions), len(templates) - 1)]
        template = {**template, "id": f"q{len(questions) + 1}"}
        questions.append(template)
        self._conversation(state).append(self._clarification_message(template, len(questions), budget, state))
        state["timeline"].append(self._event("interview_fallback", {"runtime": clarification["runtime"]}))

    @staticmethod
    def _clarification_questions(requirement: str) -> list[dict[str, Any]]:
        """Five contextual interview questions cover the first Code Contract.

        This follows the Spec-from-Doc interview contract: each prompt tells
        the user what the system understood, the missing decision, why it
        matters, a few answer directions, and preserves free-form answers.
        """
        context = requirement[:240]
        templates = [
            ("goal", "使用场景", "这个功能最终要帮谁解决什么问题？完成后最重要的结果是什么？", "先锁定业务目标，避免把同一句模糊需求理解成不同工具。", ["个人效率工具", "团队内部流程", "面向外部用户", "其他情况：请直接描述"]),
            ("inputs", "输入与示例", "用户会提供什么输入？请给一个最典型、尽量真实的样例。", "输入决定页面字段、数据类型和测试样例。", ["一段文本", "JSON 或表格数据", "上传文件", "其他情况：请直接描述"]),
            ("outputs", "结果形态", "运行完成后，用户要看到、下载或提交什么结果？", "明确结果 schema，避免只得到模糊的“处理完成”。", ["页面上的结构化结果", "清洗后的数据列表", "可下载文件", "其他情况：请直接描述"]),
            ("rules_and_boundaries", "规则与边界", "哪些规则必须遵守？遇到无效输入、缺失值或超出范围的内容时应该怎样处理？", "把业务判断和异常行为写清楚，代码才不会靠猜测实现。", ["严格报错并说明原因", "跳过无效记录并提示", "保留原始数据供核对", "其他情况：请直接描述"]),
            ("acceptance", "验收方式", "请用一句话说明什么结果算可用；如果能给出一组输入和期望输出会更好。", "这会成为自动测试和 HTML 试运行的验收依据。", ["数值或计算结果正确", "输出格式便于直接使用", "异常提示清楚", "其他情况：请直接描述"]),
        ]
        return [
            {"id": f"q{index}", "field": field, "header": header, "question": question, "reason": reason, "options": options, "requirement_context": context}
            for index, (field, header, question, reason, options) in enumerate(templates, start=1)
        ]

    def _clarification_message(self, question: dict[str, Any], round_number: int, total: int, state: dict[str, Any] | None = None) -> dict[str, Any]:
        confirmed = []
        if state:
            confirmed = self._clarification(state).get("answers", [])
        confirmed_text = "\n".join(f"- 已确认 {item['field']}：{item['answer']}" for item in confirmed[-3:])
        prior_context = confirmed_text or "- 当前只有你的初始描述，细节还没有锁定。"
        content = (
            f"【{question['header']}｜第 {round_number}/{total} 轮】\n"
            f"我目前理解：{question['requirement_context']}\n"
            f"{prior_context}\n\n"
            f"还需要确认：{question['question']}\n"
            f"为什么继续问：{question['reason']}\n"
            f"可参考：{'；'.join(question['options'])}\n\n"
            "以上只是帮助你组织思路。你可以自由回答，直接用自己的话描述；暂时不确定也可以回复“跳过”，系统会把它保留为待定项。"
        )
        return self._message(
            "assistant",
            "clarification_question",
            content,
            {"question_id": question["id"], "round": round_number, "total": total, "field": question["field"], "header": question["header"], "reason": question["reason"], "options": question["options"], "requirement_context": question["requirement_context"], "confirmed": confirmed[-3:], "runtime": self._clarification(state).get("runtime", {}) if state else {}, "mode": self._clarification(state).get("mode", "") if state else ""},
        )

    def _confirmed_requirement(self, state: dict[str, Any]) -> str:
        clarification = self._clarification(state)
        answers = clarification["answers"]
        source = str(state.get("initial_requirement") or state.get("contract", {}).get("requirement") or "")
        transcript = "\n".join(f"- {item['field']}：{item['answer']}" for item in answers)
        recognized = clarification.get("recognized", {})
        recognized_lines = []
        for field in ("goal", "input_source", "expected_output"):
            value = str(recognized.get(field) or "").strip()
            if value:
                recognized_lines.append(f"- {field}：{value}")
        key_steps = recognized.get("key_steps", [])
        if isinstance(key_steps, list) and key_steps:
            recognized_lines.append(f"- key_steps：{'；'.join(str(item) for item in key_steps if str(item).strip())}")
        open_questions = clarification.get("open_questions", [])
        open_lines = [f"- {item}" for item in open_questions if str(item).strip()]
        sections = [source]
        if recognized_lines:
            sections.append("## InterviewSubAgent 已识别的事实\n" + "\n".join(recognized_lines))
        sections.append("## 用户确认的需求澄清\n" + (transcript or "- 用户未补充具体回答"))
        if open_lines:
            sections.append("## 保留为待定项\n" + "\n".join(open_lines))
        return "\n\n".join(sections).strip()

    @staticmethod
    def _message(role: str, message_type: str, content: str, data: dict[str, Any] | None = None) -> dict[str, Any]:
        return {
            "role": role,
            "type": message_type,
            "content": content,
            "data": data or {},
            "created_at": datetime.now().isoformat(),
        }

    @staticmethod
    def _normalize_demo_api_prefix(value: str) -> str:
        """Allow the frontend's local reverse-proxy prefix, never an external URL."""
        prefix = str(value or "").strip().rstrip("/")
        if not prefix:
            return ""
        if not prefix.startswith("/") or prefix.startswith("//"):
            return ""
        if any(part in {"", ".", ".."} for part in prefix.split("/")[1:]):
            return ""
        return prefix

    def _workspace_for(self, account_id: UUID, project_id: UUID) -> Path:
        return self.user_configuration_service.resolve_local_files_workspace(account_id) / "code-projects" / str(project_id)

    def _demo_output_directory(self, account: Account, task: SpecToGraphTask) -> Path:
        """Allocate an account-scoped immutable folder for one HTML demo run."""

        target = (
            self.user_configuration_service.resolve_local_files_workspace(account.id)
            / "exports" / "code-projects" / str(task.id) / uuid4().hex
        ).resolve()
        target.mkdir(parents=True, exist_ok=False)
        return target

    def _publish_demo_file_output(
            self,
            output: dict[str, Any],
            account: Account,
            task: SpecToGraphTask,
            output_directory: Path,
    ) -> dict[str, Any]:
        """Replace a generated file path with its account-protected download URL."""

        if any("base64" in str(key).lower() for key in output):
            raise CodeFirstProjectError("生成文件禁止返回 Base64，必须返回受控文件路径")
        raw_path = output.get("file_path")
        if not isinstance(raw_path, str) or not raw_path.strip():
            return output
        path = Path(raw_path).expanduser().resolve()
        output_root = output_directory.resolve()
        if output_root not in path.parents or not path.is_file() or path.stat().st_size <= 0:
            raise CodeFirstProjectError("生成文件必须写入当前试运行的受控输出目录")
        storage_root = self.user_configuration_service.get_local_files_base_directory().resolve()
        if storage_root not in path.parents:
            raise CodeFirstProjectError("生成文件不在当前用户的本地文件工作区")
        artifact = self.file_artifact_service.create_or_update(
            account.id,
            str(path.relative_to(storage_root)),
            name=str(output.get("filename") or path.name),
            mime_type=str(output.get("mime_type") or "application/octet-stream"),
            size=path.stat().st_size,
            source_type="code_first_demo",
            source_id=task.id,
            metadata={"project_id": str(task.id), "kind": str(self._state(task).get("contract", {}).get("kind") or "")},
        )
        published = {key: value for key, value in output.items() if key != "file_path"}
        published["file_url"] = self.file_artifact_service.download_url(artifact)
        return published

    def _workspace_from_state(self, task: SpecToGraphTask, state: dict[str, Any]) -> Path:
        target_workspace = self._workspace_for(task.account_id, task.id).resolve()
        workspace = Path(str(state.get("workspace") or target_workspace)).resolve()
        allowed_root = self.user_configuration_service.resolve_local_files_workspace(task.account_id) / "code-projects"
        allowed_root = allowed_root.resolve()
        if workspace != target_workspace and allowed_root not in workspace.parents:
            legacy_workspace = self._legacy_workspace_for(task.account_id, task.id)
            if workspace != legacy_workspace or not legacy_workspace.exists():
                raise ValidateErrorException("代码项目工作区路径无效")
            target_workspace.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(legacy_workspace), str(target_workspace))
            workspace = target_workspace
            state["workspace"] = str(target_workspace)
        if not workspace.exists():
            workspace.mkdir(parents=True, exist_ok=True)
            restore_project_snapshot(workspace, dict(state.get("files") or {}))
        return workspace

    @staticmethod
    def _legacy_workspace_for(account_id: UUID, project_id: UUID) -> Path:
        """One-time bridge from the pre-account-folder Code-First layout."""
        try:
            root = Path(current_app.config["BABEL_AGENT_OS_LOCAL_DATA_DIR"])
        except RuntimeError:
            root = Path(__file__).resolve().parents[2] / "storage" / "local"
        return (root / "code-projects" / str(account_id) / str(project_id)).resolve()

    def _ensure_project_asset(self, task: SpecToGraphTask, account: Account, *, stage: str) -> SolutionAsset:
        """Return the durable asset that makes this code project discoverable.

        A code-first project is already a user asset before it becomes a
        Workflow.  Keeping one asset id through every milestone makes the
        generated files, tests, demo evidence and final graph auditable from
        the normal asset page instead of hiding them in a task record.
        """
        state = self._state(task)
        asset_id = state.get("asset_id")
        if asset_id:
            try:
                asset = self.db.session.query(SolutionAsset).filter(
                    SolutionAsset.id == UUID(str(asset_id)),
                    SolutionAsset.account_id == account.id,
                ).one_or_none()
            except ValueError:
                asset = None
            if asset:
                return asset

        asset_id = uuid7()
        asset = SolutionAsset(
            id=asset_id,
            account_id=account.id,
            name=str(state.get("contract", {}).get("name") or "代码项目")[:255],
            asset_type="code_project",
            source_type="code_first",
            status="draft",
            description=str(state.get("contract", {}).get("requirement") or "")[:1024],
            asset_metadata={
                "mvp": "code_first",
                "project_id": str(task.id),
                "phase": stage,
                "html_verified": False,
            },
        )
        state["asset_id"] = str(asset_id)
        self.db.session.add(asset)
        self._append_asset_version(task, state, asset, stage=stage)
        task.checkpoint = self._checkpoint(state)
        return asset

    def _append_asset_version(
        self,
        task: SpecToGraphTask,
        state: dict[str, Any],
        asset: SolutionAsset,
        *,
        stage: str,
        quality: dict[str, Any] | None = None,
        workflow_id: UUID | None = None,
        graph: dict[str, Any] | None = None,
    ) -> SolutionAssetVersion:
        """Persist a self-contained milestone snapshot on the project asset."""
        version_number = self._next_asset_version_number(asset)

        contract = dict(state.get("contract") or {})
        files = dict(state.get("files") or {})
        snapshot = {
            "entrypoint": "code_first",
            "project_id": str(task.id),
            "asset_id": str(asset.id),
            "stage": stage,
            "contract": contract,
            "files": files,
            "timeline": list(state.get("timeline") or []),
            "quality_gate": quality or dict(task.progress or {}).get("quality_gate", {}),
            "system_validation": dict(state.get("system_validation") or dict(task.progress or {}).get("system_validation", {})),
            "html_demo_run": dict(state.get("last_run") or {}),
            "conversation": list(self._conversation(state)),
            "clarification": deepcopy(self._clarification(state)),
            "tool_calls": "TODO: product/business tool discovery and binding are deferred",
        }
        compiled = workflow_id is not None and graph is not None
        version = SolutionAssetVersion(
            id=uuid7(),
            asset_id=asset.id,
            account_id=asset.account_id,
            workflow_id=workflow_id,
            version_number=version_number,
            source_text=str(contract.get("requirement") or ""),
            supplement_text="",
            spec=contract,
            mermaid="flowchart TD\n  code[代码与单测] --> demo[固定 HTML 试运行] --> workflow[Workflow]",
            node_summaries=(
                [{"node_id": "code", "node_name": "已验证代码", "workflow_node_type": "code", "status": "generated"}]
                if compiled
                else [{"node_id": "project", "node_name": "代码项目", "workflow_node_type": "code_project", "status": stage}]
            ),
            node_notes=[],
            change_summary=[self._asset_stage_summary(stage)],
            draft_graph=graph or {},
            generation_source="code_first",
            snapshot=snapshot,
        )
        asset.current_version_id = version.id
        asset.updated_at = datetime.now()
        asset.asset_metadata = {
            **dict(asset.asset_metadata or {}),
            "project_id": str(task.id),
            "phase": stage,
            "html_verified": bool((state.get("last_run") or {}).get("status") == "succeeded"),
        }
        self.db.session.add(version)
        return version

    def _next_asset_version_number(self, asset: SolutionAsset) -> int:
        return (
            self.db.session.query(SolutionAssetVersion)
            .filter(SolutionAssetVersion.asset_id == asset.id)
            .count()
            + 1
        )

    def _next_graph_version_number(self, workflow_id: UUID) -> int:
        """Keep graph history monotonic even when prior versions came from manual edits."""
        latest = (
            self.db.session.query(WorkflowGraphVersion.version_number)
            .filter(WorkflowGraphVersion.workflow_id == workflow_id)
            .order_by(WorkflowGraphVersion.version_number.desc())
            .first()
        )
        return int(latest[0]) + 1 if latest else 1

    @staticmethod
    def _asset_stage_summary(stage: str) -> str:
        labels = {
            "clarification_started": "已创建需求澄清会话，等待补齐代码契约。",
            "code_and_tests_ready": "已生成代码、单测与真实验收样例，并通过系统验证。",
            "system_acceptance_backfilled": "已为历史项目补做真实 CLI 验收，修复后才开放用户试运行。",
            "asset_backfilled": "已将已有代码项目补录为可导航资产。",
            "project_asset_ready": "已建立代码项目资产基线。",
            "html_demo_run": "已记录一次固定 HTML 试运行及其输入输出。",
            "feedback_repaired": "已记录用户反馈、代码修复与回归测试结果。",
            "workflow_compiled": "已由固定 HTML 成功试运行的代码编译为 Workflow 初始版本。",
            "workflow_input_contract_upgraded": "已更新 Workflow 的业务输入字段，并保留上一版图快照。",
        }
        return labels.get(stage, f"已保存项目阶段：{stage}。")

    def _dump_project(self, task: SpecToGraphTask, account: Account | None, *, include_files: bool) -> dict[str, Any]:
        del account
        state = self._state(task)
        demo_token = state.get("demo_token", "")
        result = {
            "project_id": str(task.id), "status": task.status, "current_step": task.current_step,
            "contract": state.get("contract", {}), "quality_gate": dict(task.progress or {}).get("quality_gate", {}),
            "system_validation": state.get("system_validation", dict(task.progress or {}).get("system_validation", {})),
            "last_run": state.get("last_run", {}), "timeline": state.get("timeline", []),
            "conversation": self._conversation(state),
            "last_repair": state.get("last_repair", {}),
            "clarification": self._clarification(state),
            "demo_url": f"/agentos/code-projects/{task.id}/demo?token={demo_token}",
            "workflow_id": state.get("confirmed_workflow_id", ""),
            "asset_id": state.get("asset_id", ""),
        }
        if include_files:
            result["files"] = state.get("files", {})
        return result

    @staticmethod
    def _event(event_type: str, payload: dict[str, Any]) -> dict[str, Any]:
        return {"type": event_type, "created_at": datetime.now().isoformat(), "payload": payload}

    @staticmethod
    def _variable(
        name: str,
        description: str,
        value: dict[str, Any],
        variable_type: str = "object",
        *,
        required: bool = True,
        meta: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        return {
            "name": name,
            "description": description,
            "required": required,
            "type": variable_type,
            "value": value,
            "meta": meta or {},
        }

    def _build_workflow_graph(self, code: str, contract: dict[str, Any]) -> dict[str, Any]:
        start_id, code_id, end_id = str(uuid4()), str(uuid4()), str(uuid4())
        raw_contract_inputs = contract.get("inputs")
        contract_inputs: list[dict[str, Any]] = (
            [item for item in raw_contract_inputs if isinstance(item, dict)]
            if isinstance(raw_contract_inputs, list)
            else []
        )
        raw_example_input = contract.get("example_input")
        example_input: dict[str, Any] = raw_example_input if isinstance(raw_example_input, dict) else {}
        start_inputs: list[dict[str, Any]] = []
        code_inputs: list[dict[str, Any]] = []
        for field in contract_inputs:
            name = str(field.get("name") or "").strip()
            if not name:
                continue
            label = str(field.get("label") or name)
            variable_type = self._workflow_variable_type(field, example_input.get(name))
            hint = self._workflow_input_hint(variable_type, label)
            meta = {"label": label, "placeholder": hint}
            if isinstance(field.get("options"), list):
                meta["options"] = [str(option) for option in field["options"]]
            if variable_type == "list[object]":
                # 记录数组确实需要保留对象结构；调试器据此使用 JSON 编辑器而非标签输入。
                meta["structured"] = True
            start_inputs.append(self._variable(
                name,
                hint,
                {"type": "literal", "content": example_input.get(name)},
                variable_type,
                required=bool(field.get("required")),
                meta=meta,
            ))
            code_inputs.append(self._variable(
                name,
                label,
                {"type": "ref", "content": {"ref_node_id": start_id, "ref_var_name": name}},
                variable_type,
                required=bool(field.get("required")),
            ))
        return {
            "nodes": [
                {"id": start_id, "source_node_id": "start", "node_type": "start", "title": "填写业务输入", "position": {"x": 0, "y": 0}, "inputs": start_inputs},
                {"id": code_id, "source_node_id": "code", "node_type": "code", "title": "已验证代码", "description": str(contract.get("requirement") or ""), "position": {"x": 300, "y": 0}, "code": code, "dependencies": [], "inputs": code_inputs, "outputs": [self._variable("output", "代码返回结果", {"type": "generated"})], "implementation_status": "generated", "schema_inputs": contract_inputs},
                {"id": end_id, "source_node_id": "end", "node_type": "end", "title": "输出结果", "position": {"x": 600, "y": 0}, "outputs": [self._variable("result", "工作流结果", {"type": "ref", "content": {"ref_node_id": code_id, "ref_var_name": "output"}})]},
            ],
            "edges": [
                {"id": str(uuid4()), "source": start_id, "source_type": "start", "source_handle_id": None, "target": code_id, "target_type": "code"},
                {"id": str(uuid4()), "source": code_id, "source_type": "code", "source_handle_id": None, "target": end_id, "target_type": "end"},
            ],
        }

    @staticmethod
    def _workflow_variable_type(field: dict[str, Any], example: Any) -> str:
        field_type = str(field.get("type") or "")
        if field_type in {"textarea", "text"}:
            return "text"
        if field_type == "select":
            return "string"
        if field_type != "json":
            return "string"
        if isinstance(example, list):
            if all(isinstance(item, (int, float)) and not isinstance(item, bool) for item in example):
                return "list[float]"
            if all(isinstance(item, str) for item in example):
                return "list[string]"
            if all(isinstance(item, dict) for item in example):
                return "list[object]"
        return "json"

    @staticmethod
    def _workflow_input_hint(variable_type: str, label: str) -> str:
        if variable_type == "text":
            return f"请输入需要处理的{label}"
        if variable_type == "list[object]":
            return f"请输入{label}的 JSON 数组"
        if variable_type.startswith("list["):
            return f"请输入{label}，每项单独填写"
        if variable_type == "json":
            return f"请输入{label}的 JSON 内容"
        return f"请输入或选择{label}"

    def _run_coding_agent(
        self,
        workspace: Path,
        contract: dict[str, Any],
        request_payload: dict[str, Any],
        account: Account,
        repair_context: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Let the user's selected/default model improve real workspace files.

        The agent receives only controlled project read/write/test tools.  It
        cannot discover or invoke product/business tools, vector stores or MCP
        integrations.  If no model is configured, the proven baseline remains
        the intentionally simple code-generation fallback.
        """

        raw_model_config = request_payload.get("model_config")
        model_config: dict[str, Any] = raw_model_config if isinstance(raw_model_config, dict) else {}
        selected_id = str(model_config.get("runtime_config_id") or model_config.get("config_id") or "")
        query = self.db.session.query(UserRuntimeConfig).filter(
            UserRuntimeConfig.account_id == account.id,
            UserRuntimeConfig.config_type == "chat_model",
        )
        if selected_id:
            try:
                runtime_config = query.filter(UserRuntimeConfig.id == UUID(selected_id)).one_or_none()
            except ValueError:
                runtime_config = None
        else:
            # P0 policy: one available model is used; with several models use a
            # stable default.  Capability labels/evaluations are intentionally
            # not introduced here.
            runtime_config = query.order_by(UserRuntimeConfig.updated_at.desc(), UserRuntimeConfig.created_at.desc()).first()
        if not runtime_config:
            return {
                "runtime": "deterministic_baseline",
                "status": "skipped",
                "reason": "no_chat_model",
                "system_validation": run_system_acceptance(workspace, contract),
            }
        try:
            model = self.language_model_service.load_language_model({
                "runtime_config_id": str(runtime_config.id), "account_id": str(account.id),
                "display_name": runtime_config.display_name, "model": runtime_config.model_name,
                "provider_style": (runtime_config.extra or {}).get("provider_style", "openai"), "parameters": {},
            })
            if not isinstance(model, BaseChatModel):
                return {
                    "runtime": "deterministic_baseline",
                    "status": "skipped",
                    "reason": "unsupported_chat_model",
                    "system_validation": run_system_acceptance(workspace, contract),
                }

            @tool
            def read_project_file(path: str) -> str:
                """Read a project file, including AGENTS.md and persisted requirement/plan/feedback context."""
                return read_project_files(workspace).get(path, "文件不存在")

            @tool
            def write_project_source(path: str, content: str) -> str:
                """Write a complete project source file. Only app.py, tests/test_app.py and AGENTS.md are allowed."""
                write_project_file(workspace, path, content)
                return f"已写入 {path}"

            @tool
            def run_project_validation() -> str:
                """Run compile, unit tests and the real CLI acceptance sample before user testing."""
                return str(run_system_acceptance(workspace, contract))

            agent = create_deep_agent(
                model=model,
                tools=[read_project_file, write_project_source, run_project_validation],
                system_prompt=(
                    "你是 CodeImplementationSubAgent。你只负责这个本地项目的代码和测试。"
                    "先读 AGENTS.md、requirement.md、plan.md、feedback.md，再读 app.py 和 tests/test_app.py；按需求修改最少必要代码。"
                    "必须调用 run_project_validation；它包含单测和真实 CLI 验收样例。失败时修复并重跑，未通过不得声称可交付。"
                    "只要功能会生成文件，必须把真实文件写入 params['__file_output_dir']（无该参数时仅能用项目内 outputs/），"
                    "返回 file_path、filename、mime_type 等轻量元数据；严禁返回 Base64、data URI 或把文件字节塞进 JSON。"
                    "平台负责将受控路径登记为用户可下载的 file_url。"
                    "不要调用任何业务工具、网络、MCP、向量库或外部服务。"
                ),
                skills=None,
                name="CodeImplementationSubAgent",
            )
            agent.invoke({"messages": [HumanMessage(content=(
                f"需求：{contract.get('requirement', '')}\n"
                f"Schema：{contract}\n"
                f"修复上下文：{json.dumps(repair_context or {}, ensure_ascii=False)}\n"
                "请在同一工作区完成代码修改、单测与真实 CLI 验收。"
            ))]})
            system_validation = run_system_acceptance(workspace, contract)
            if not system_validation["passed"]:
                # One explicit repair pass keeps the agent loop tied to a real
                # executable result, rather than treating unit tests as proof.
                agent.invoke({"messages": [HumanMessage(content=f"系统验收失败：{system_validation}。请读取 AGENTS.md 和 feedback.md，修复 app.py 或测试，并再次调用 run_project_validation。")]} )
                system_validation = run_system_acceptance(workspace, contract)
            return {
                "runtime": "deepagents.create_deep_agent",
                "status": "completed" if system_validation["passed"] else "needs_repair",
                "model": runtime_config.model_name,
                "quality_gate": system_validation["quality_gate"],
                "system_validation": system_validation,
            }
        except Exception as exc:  # model/tool boundary must not block a usable baseline
            return {
                "runtime": "deterministic_baseline",
                "status": "fallback",
                "reason": f"{type(exc).__name__}: {str(exc)[:300]}",
                "system_validation": run_system_acceptance(workspace, contract),
            }
