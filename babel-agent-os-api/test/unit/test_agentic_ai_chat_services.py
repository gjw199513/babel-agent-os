# pyright: reportArgumentType=false
from datetime import datetime
from types import SimpleNamespace
from typing import cast

from internal.core.agentic_ai_chat_services import CASE_SPECS, _agents_markdown, _prompt_text
from internal.model import WorkbenchProjectAsset
from internal.service.workbench_service import PROJECT_ASSET_TYPE_PRIORITY, WorkbenchService


class _Prompt:
    def __init__(self, name: str):
        self.name = name


class _Tool:
    name = "本地安全工具"
    method = "LOCAL_FIXTURE"


class _Workflow:
    def __init__(self, name: str, status: str, passed: bool):
        self.name = name
        self.status = status
        self.is_debug_passed = passed


def test_each_agentic_case_has_source_prompt_workflow_and_safe_chat_contract():
    assert len(CASE_SPECS) == 8
    for spec in CASE_SPECS:
        prompt = _prompt_text(spec)
        agents = _agents_markdown(
            spec,
            _Prompt(f"{spec.case_name}｜对话服务执行设定"),
            _Tool(),
            [_Workflow(f"{spec.case_name}-Agent设计版", "published", True), _Workflow(f"{spec.case_name}-SpecToGraph生成版", "draft", False)],
        )
        assert spec.source_contract in prompt
        assert spec.safety_boundary in prompt
        assert "## 标准流程" in prompt
        assert "## 资产组装" in agents
        assert "本地安全工具" in agents
        assert "待通用运行时验收" in agents


def test_project_asset_priority_keeps_services_and_runnable_assets_before_configuration():
    input_types = ["prompt", "tool_provider", "workflow", "chat_service", "skill", "structured_service"]
    ordered_types = [
        str(reference.asset_type)
        for reference in sorted(
            [
                cast(
                    WorkbenchProjectAsset,
                    SimpleNamespace(asset_type=asset_type, sort_order=index, created_at=datetime(2026, 1, 1)),
                )
                for index, asset_type in enumerate(input_types)
            ],
            key=WorkbenchService._project_asset_sort_key,
        )
    ]

    assert ordered_types == ["chat_service", "structured_service", "skill", "workflow", "tool_provider", "prompt"]
    assert PROJECT_ASSET_TYPE_PRIORITY["tool_provider"] < PROJECT_ASSET_TYPE_PRIORITY["prompt"]
