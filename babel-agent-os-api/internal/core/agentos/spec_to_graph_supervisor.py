#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DeepAgent-first Spec-to-Graph orchestration runtime."""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Annotated, Any, TypedDict, cast

from deepagents import create_deep_agent
from deepagents.middleware.subagents import CompiledSubAgent
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, AnyMessage, HumanMessage
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages


StageCallback = Callable[[dict[str, Any]], dict[str, Any]]
ProgressCallback = Callable[[str, str, dict[str, Any]], None]
AutonomousRunner = Callable[[], Any]


class FunctionalSubAgentState(TypedDict):
    """Minimal state contract required by DeepAgent ``CompiledSubAgent``."""

    messages: Annotated[list[AnyMessage], add_messages]


class SpecToGraphSupervisorError(RuntimeError):
    """Raised when the Supervisor cannot complete its constrained stage plan."""


def run_autonomous_subagent(
    *,
    model: BaseChatModel,
    name: str,
    description: str,
    system_prompt: str,
    user_prompt: str,
    runner: AutonomousRunner,
) -> tuple[Any, dict[str, Any]]:
    """Run one constrained DeepAgent subagent and return its structured result.

    The callback is deliberately the only capability exposed to the subagent.
    This keeps the interview stage autonomous while preventing it from writing
    files, compiling a graph, or committing an asset.  A missing callback result
    is treated as a hard failure instead of accepting the supervisor's prose.
    """

    result_holder: dict[str, Any] = {}
    graph = StateGraph(FunctionalSubAgentState)

    def execute(state: FunctionalSubAgentState) -> dict[str, list[AIMessage]]:
        del state
        result_holder["result"] = runner()
        return {
            "messages": [AIMessage(content=json.dumps({
                "subagent": name,
                "status": "completed",
            }, ensure_ascii=False))],
        }

    graph.add_node("execute", execute)
    graph.add_edge(START, "execute")
    graph.add_edge("execute", END)
    compiled = cast(CompiledSubAgent, {
        "name": name,
        "description": description,
        "runnable": graph.compile(name=name),
    })
    # Keep the default general-purpose branch disabled: interview output must
    # come from the constrained subagent and its structured contract only.
    rejecting = StateGraph(FunctionalSubAgentState)

    def reject(state: FunctionalSubAgentState) -> dict[str, list[AIMessage]]:
        del state
        raise SpecToGraphSupervisorError(
            f"Spec-to-Graph 禁止使用 general-purpose 子 Agent（{name}）"
        )

    rejecting.add_node("reject", reject)
    rejecting.add_edge(START, "reject")
    rejecting.add_edge("reject", END)
    disabled = cast(CompiledSubAgent, {
        "name": "general-purpose",
        "description": "禁用分支：只允许受限的访谈子 Agent。",
        "runnable": rejecting.compile(name=f"Disabled{name}GeneralPurpose"),
    })
    agent = create_deep_agent(
        model=model,
        tools=[],
        system_prompt=system_prompt,
        subagents=[compiled, disabled],
        skills=None,
        name=f"{name}Supervisor",
    )
    agent.invoke({"messages": [HumanMessage(content=user_prompt)]})
    if "result" not in result_holder:
        raise SpecToGraphSupervisorError(f"{name} 未执行受限结构化任务")
    return result_holder["result"], {
        "runtime": "deepagents.create_deep_agent",
        "supervisor": f"{name}Supervisor",
        "subagent": name,
        "status": "completed",
    }


STAGE_ORDER = (
    "requirement",
    "capability",
    "execution_detail",
    "graph_compiler",
    "graph_validator",
)

STAGE_AGENT_NAMES = {
    "requirement": "RequirementSubAgent",
    "capability": "CapabilitySubAgent",
    "execution_detail": "ExecutionDetailSubAgent",
    "graph_compiler": "GraphCompilerSubAgent",
    "graph_validator": "GraphValidatorSubAgent",
}

STAGE_DESCRIPTIONS = {
    "requirement": "抽取目标、输入、输出和关键步骤，并识别核心缺口。必须作为第一个阶段调用。",
    "capability": "根据已确认需求规划真实执行能力、能力绑定候选和显式能力缺口。",
    "execution_detail": "检查执行参数并生成受限追问，不得修改需求或编译图。",
    "graph_compiler": "把已确认需求和能力规划编译成结构化候选图，不负责资产提交。",
    "graph_validator": "独立校验候选图、能力缺口和输入输出闭合，任何预览都不能绕过。",
}

SUPERVISOR_PROMPT = """你是 AgentOS Spec-to-Graph 的 DeepAgent Supervisor。

你的职责是维护显式计划，并且只通过 task 工具依次调用以下受限功能子 Agent：
1. RequirementSubAgent
2. CapabilitySubAgent
3. ExecutionDetailSubAgent
4. GraphCompilerSubAgent
5. GraphValidatorSubAgent

硬约束：
- 严格按上述顺序，每个子 Agent 最多调用一次，不得并行或跳过。
- 自动重试时只调用请求中列出的剩余阶段，不得重复已经完成的阶段。
- 每次 task 描述只要求完成该子 Agent 的单一职责。
- 不得调用 general-purpose 子 Agent。
- 不得写文件、执行命令、确认用户意图或提交任何资产。
- 子 Agent 报错时停止，不得假装完成；最终只总结各阶段是否完成。
"""


@dataclass
class SpecToGraphSupervisor:
    """One-request DeepAgent Supervisor with constrained LangGraph branches."""

    model: BaseChatModel
    callbacks: Mapping[str, StageCallback]
    request_state: dict[str, Any]
    max_attempts: int = 2
    stage_results: dict[str, dict[str, Any]] = field(default_factory=dict)
    trace: list[dict[str, Any]] = field(default_factory=list)
    progress_callback: ProgressCallback | None = None

    def run(self) -> dict[str, Any]:
        """Run the DeepAgent loop, retrying once with validation feedback."""
        errors: list[dict[str, Any]] = []
        for attempt in range(1, self.max_attempts + 1):
            try:
                if len(self.trace) < len(STAGE_ORDER):
                    agent = self._build_agent()
                    feedback = errors[-1]["message"] if errors else ""
                    self._invoke_agent(agent, self._build_user_prompt(attempt, feedback))
                self._assert_complete_trace()
                validation = self.stage_results["graph_validator"]
                if validation.get("blocking"):
                    raise SpecToGraphSupervisorError(
                        _clean_error_message(validation.get("summary") or "Graph Validator 未通过")
                    )
                status = "needs_repair" if validation.get("status") == "needs_repair" else "completed"
                blocking_reason = (
                    _clean_error_message(validation.get("summary") or "存在需要修复的代码节点")
                    if status == "needs_repair" else ""
                )
                return {
                    "status": status,
                    "retry_count": attempt - 1,
                    "stage_results": dict(self.stage_results),
                    "orchestration": self._build_orchestration(
                        status,
                        attempt - 1,
                        errors,
                        blocking_reason=blocking_reason,
                    ),
                }
            except Exception as exc:  # noqa: BLE001 - boundary normalizes model/tool failures
                errors.append({
                    "attempt": attempt,
                    "type": type(exc).__name__,
                    "message": _clean_error_message(exc),
                })

        return {
            "status": "paused",
            "retry_count": max(self.max_attempts - 1, 0),
            "stage_results": dict(self.stage_results),
            "orchestration": self._build_orchestration("paused", max(self.max_attempts - 1, 0), errors),
        }

    def _build_agent(self):
        subagents = [self._build_subagent(stage) for stage in STAGE_ORDER]
        # Deep Agents 0.5.x auto-adds a general-purpose branch. Override it with
        # a rejecting compiled branch so this product flow exposes no open-ended worker.
        subagents.append(self._build_rejecting_general_purpose_subagent())
        return create_deep_agent(
            model=self.model,
            tools=[],
            system_prompt=SUPERVISOR_PROMPT,
            subagents=subagents,
            skills=None,
            name="SpecToGraphDeepAgentSupervisor",
        )

    def _build_subagent(self, stage: str) -> CompiledSubAgent:
        graph = StateGraph(FunctionalSubAgentState)

        def execute(state: FunctionalSubAgentState) -> dict[str, list[AIMessage]]:
            del state
            result = self._invoke_stage(stage)
            return {
                "messages": [AIMessage(content=json.dumps({
                    "stage": stage,
                    "status": "completed",
                    "summary": result.get("summary", "阶段完成"),
                }, ensure_ascii=False))],
            }

        graph.add_node("execute", execute)
        graph.add_edge(START, "execute")
        graph.add_edge("execute", END)
        return cast(CompiledSubAgent, {
            "name": STAGE_AGENT_NAMES[stage],
            "description": STAGE_DESCRIPTIONS[stage],
            "runnable": graph.compile(name=STAGE_AGENT_NAMES[stage]),
        })

    def _build_rejecting_general_purpose_subagent(self) -> CompiledSubAgent:
        graph = StateGraph(FunctionalSubAgentState)

        def reject(state: FunctionalSubAgentState) -> dict[str, list[AIMessage]]:
            del state
            raise SpecToGraphSupervisorError("Spec-to-Graph 禁止使用 general-purpose 子 Agent")

        graph.add_node("reject", reject)
        graph.add_edge(START, "reject")
        graph.add_edge("reject", END)
        return cast(CompiledSubAgent, {
            "name": "general-purpose",
            "description": "禁用分支：Spec-to-Graph 只能调用五个受限功能子 Agent。",
            "runnable": graph.compile(name="DisabledGeneralPurposeSubAgent"),
        })

    def _invoke_stage(self, stage: str) -> dict[str, Any]:
        expected_index = len(self.trace)
        if expected_index >= len(STAGE_ORDER) or STAGE_ORDER[expected_index] != stage:
            expected = STAGE_ORDER[expected_index] if expected_index < len(STAGE_ORDER) else "none"
            raise SpecToGraphSupervisorError(f"子 Agent 调用顺序错误：期望 {expected}，实际 {stage}")
        callback = self.callbacks.get(stage)
        if callback is None:
            raise SpecToGraphSupervisorError(f"缺少 {stage} 阶段执行器")
        self._publish_progress(stage, "running")
        result = callback(self._callback_context())
        if not isinstance(result, dict):
            raise SpecToGraphSupervisorError(f"{stage} 未返回结构化结果")
        self.stage_results[stage] = result
        self.trace.append({
            "stage": stage,
            "subagent": STAGE_AGENT_NAMES[stage],
            "status": "completed",
        })
        self._publish_progress(stage, "completed")
        return result

    def _publish_progress(self, stage: str, status: str) -> None:
        if self.progress_callback is None:
            return
        self.progress_callback(stage, status, {
            "stage_results": dict(self.stage_results),
            "trace": list(self.trace),
        })

    def _callback_context(self) -> dict[str, Any]:
        return {
            "request": self.request_state,
            "stage_results": dict(self.stage_results),
            "trace": list(self.trace),
        }

    def _invoke_agent(self, agent: Any, prompt: str) -> Any:
        """Invoke the actual DeepAgent graph; isolated for deterministic tests."""
        return agent.invoke({"messages": [HumanMessage(content=prompt)]})

    def _invoke_stages_directly(self) -> None:
        """Execute compiled stage callbacks without a model, used by unit/API fakes."""
        for stage in STAGE_ORDER[len(self.trace):]:
            self._invoke_stage(stage)

    def _assert_complete_trace(self) -> None:
        actual = tuple(item["stage"] for item in self.trace)
        if actual != STAGE_ORDER:
            missing = [stage for stage in STAGE_ORDER if stage not in actual]
            raise SpecToGraphSupervisorError(
                f"Supervisor 未完成受限计划；actual={list(actual)}；missing={missing}"
            )

    def _build_user_prompt(self, attempt: int, feedback: str) -> str:
        remaining_stages = STAGE_ORDER[len(self.trace):]
        payload = {
            "objective": "把当前输入编译为经过验证的 Graph Preview",
            "attempt": attempt,
            "completed_stages": [item["stage"] for item in self.trace],
            "required_remaining_stage_order": [STAGE_AGENT_NAMES[stage] for stage in remaining_stages],
            "input_type": self.request_state.get("input_type") or "text",
        }
        if feedback:
            payload["previous_failure"] = feedback
            payload["retry_instruction"] = "根据失败反馈继续执行剩余计划，这是最后一次自动重试。"
        return json.dumps(payload, ensure_ascii=False)

    def _build_orchestration(
            self,
            status: str,
            retry_count: int,
            errors: list[dict[str, Any]],
            blocking_reason: str = "",
    ) -> dict[str, Any]:
        completed = [item["stage"] for item in self.trace]
        next_stage = next((stage for stage in STAGE_ORDER if stage not in completed), "")
        if status == "needs_repair":
            next_stage = "repair_failed_nodes"
        return {
            "runtime": "deepagents.create_deep_agent",
            "supervisor": "SpecToGraphDeepAgentSupervisor",
            "status": status,
            "execution_plan": {
                "steps": [
                    {"stage": stage, "subagent": STAGE_AGENT_NAMES[stage]}
                    for stage in STAGE_ORDER
                ],
                "completed_steps": completed,
                "current_step": next_stage,
                "next_step": next_stage,
                "blocking_reason": (
                    errors[-1]["message"] if status == "paused" and errors else blocking_reason
                ),
            },
            "trace": list(self.trace),
            "retry_count": retry_count,
            "errors": errors,
        }


def _clean_error_message(value: object) -> str:
    message = str(value).strip() or "未知执行错误"
    return message[:1000]
