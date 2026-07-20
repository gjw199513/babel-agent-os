from internal.service.chat_service_config_service import ChatServiceConfigService
from internal.entity.workflow_entity import WorkflowStatus
from typing import Any, cast
from uuid import UUID, uuid4


class _WorkflowQuery:
    def __init__(self, records):
        self.records = records

    def filter(self, *args):
        return self

    def all(self):
        return self.records


class _WorkflowSession:
    def __init__(self, records):
        self.records = records

    def query(self, _model):
        return _WorkflowQuery(self.records)


class _WorkflowDb:
    def __init__(self, records):
        self.session = _WorkflowSession(records)


class _WorkflowRecord:
    def __init__(self, workflow_id, status):
        self.id = workflow_id
        self.status = status
        self.name = f"Workflow {workflow_id}"
        self.tool_call_name = f"workflow_{workflow_id}"
        self.icon = ""
        self.description = "test workflow"


class _ProviderToolQuery:
    def __init__(self, records):
        self.records = records

    def filter(self, *args):
        return self

    def one_or_none(self):
        return self.records[0] if len(self.records) == 1 else None

    def all(self):
        return self.records


class _ProviderToolSession:
    def __init__(self, records):
        self.records = records

    def query(self, _model):
        return _ProviderToolQuery(self.records)


class _ProviderToolDb:
    def __init__(self, records):
        self.session = _ProviderToolSession(records)


class _ProviderRecord:
    def __init__(self, provider_id):
        self.id = provider_id
        self.name = "案例 Worker"
        self.description = "本地案例执行器"
        self.source_type = "worker"
        self.status = "active"


class _ProviderToolRecord:
    def __init__(self, provider_id, tool_id, name):
        self.id = tool_id
        self.provider = _ProviderRecord(provider_id)
        self.name = name
        self.description = "执行本地案例"


def test_prompt_resource_references_resolve_bound_tool_and_workflow_names():
    prompt = (
        "优先调用 {{tool:api_tool:provider-1:search_weather}}，"
        "必要时再调用 {{workflow:wf_weather_analysis|workflow-1}}。"
    )
    tools = [{
        "type": "api_tool",
        "provider": {"id": "provider-1"},
        "tool": {"id": "tool-1", "name": "search_weather"},
    }]
    workflows = [{
        "id": "workflow-1",
        "name": "天气分析",
        "tool_call_name": "weather_analysis",
    }]

    resolved = ChatServiceConfigService.resolve_prompt_resource_references(
        prompt,
        tools,
        workflows,
    )

    assert resolved == "优先调用 tool-1_search_weather，必要时再调用 wf_weather_analysis。"


def test_prompt_resource_references_resolve_semantic_markers_without_ids():
    prompt = (
        "调用 {{tool:api_tool:天气服务:search_weather}}，"
        "再执行 {{workflow:wf_weather_analysis}}。"
    )
    tools = [{
        "type": "api_tool",
        "provider": {"id": "provider-1", "name": "天气服务"},
        "tool": {"id": "tool-1", "name": "search_weather"},
    }]
    workflows = [{
        "id": "workflow-1",
        "name": "天气分析",
        "tool_call_name": "weather_analysis",
    }]

    resolved = ChatServiceConfigService.resolve_prompt_resource_references(
        prompt,
        tools,
        workflows,
        preserve_unknown=False,
    )

    assert resolved == "调用 tool-1_search_weather，再执行 wf_weather_analysis。"


def test_prompt_resource_references_block_ambiguous_semantic_marker():
    prompt = "调用 {{tool:mcp_tool:同名服务:search}}。"
    tools = [
        {"type": "mcp_tool", "provider": {"id": "p1", "name": "同名服务"}, "tool": {"id": "t1", "name": "search"}},
        {"type": "mcp_tool", "provider": {"id": "p2", "name": "同名服务"}, "tool": {"id": "t2", "name": "search"}},
    ]

    resolved = ChatServiceConfigService.resolve_prompt_resource_references(
        prompt,
        tools,
        [],
        preserve_unknown=False,
    )

    assert "{{tool:" not in resolved
    assert "未绑定 tool 引用" in resolved


def test_prompt_resource_references_keep_unknown_markers_for_editing():
    prompt = "不要丢失 {{tool:missing:resource}} 这个未绑定引用。"

    resolved = ChatServiceConfigService.resolve_prompt_resource_references(prompt, [], [])

    assert resolved == prompt


def test_prompt_resource_references_resolve_bound_skill_and_block_unknown_runtime_marker():
    skill_id = "019f6a87-b084-7a5f-b7e0-66aaa35a0d54"
    prompt = f"执行前读取 {{{{skill:{skill_id}}}}}，不要调用 {{{{workflow:missing}}}}。"

    resolved = ChatServiceConfigService.resolve_prompt_resource_references(
        prompt,
        [],
        [],
        [{"id": skill_id, "name": "论文评审 Skill"}],
        preserve_unknown=False,
    )

    assert "Skill「论文评审 Skill」" in resolved
    assert f'read_skill_file(skill_id="{skill_id}")' in resolved
    assert "{{workflow:" not in resolved


def test_draft_workflow_binding_is_retained_while_only_published_workflow_is_runnable():
    """Reading config must not erase a project-bound draft Workflow."""
    published = UUID("00000000-0000-0000-0000-000000000001")
    draft = UUID("00000000-0000-0000-0000-000000000002")
    service = ChatServiceConfigService(
        db=cast(Any, _WorkflowDb([
            _WorkflowRecord(published, WorkflowStatus.PUBLISHED),
            _WorkflowRecord(draft, WorkflowStatus.DRAFT),
        ])),
        api_provider_manager=cast(Any, None),
        mcp_provider_manager=cast(Any, None),
        builtin_provider_manager=cast(Any, None),
    )

    runtime_workflows, retained_bindings = service._process_and_validate_workflows([published, draft])

    assert retained_bindings == [published, draft]
    assert [workflow["id"] for workflow in runtime_workflows] == [str(published)]


def test_legacy_provider_tool_name_is_migrated_to_a_stable_uuid_binding():
    provider_id = uuid4()
    tool_id = uuid4()
    account_id = uuid4()
    service = ChatServiceConfigService(
        db=cast(Any, _ProviderToolDb([
            _ProviderToolRecord(provider_id, tool_id, "本地案例执行"),
        ])),
        api_provider_manager=cast(Any, None),
        mcp_provider_manager=cast(Any, None),
        builtin_provider_manager=cast(Any, None),
    )

    tools, bindings = service._process_and_validate_tools([{
        "type": "provider_tool",
        "provider_id": str(provider_id),
        "tool_id": "本地案例执行",
        "params": {},
    }], account_id)

    assert bindings == [{
        "type": "provider_tool",
        "provider_id": str(provider_id),
        "tool_id": str(tool_id),
        "params": {},
    }]
    assert tools[0]["tool"]["id"] == str(tool_id)
