from uuid import uuid4

from internal.core.workflow import Workflow
from internal.core.workflow.entities.workflow_entity import WorkflowConfig
from internal.service import LanguageModelService


def variable(name, value, variable_type="string"):
    return {
        "name": name,
        "type": variable_type,
        "required": True,
        "value": value,
    }


def edge(source, source_type, target, target_type):
    return {
        "id": str(uuid4()),
        "source": str(source),
        "source_type": source_type,
        "source_handle_id": None,
        "target": str(target),
        "target_type": target_type,
    }


class FakeChunk:
    def __init__(self, content):
        self.content = content


class FakeStructuredLLM:
    def stream(self, _prompt):
        yield FakeChunk('{"city":"上海","priority":2}')


def test_parameter_extractor_completes_structured_route_with_selected_model(monkeypatch):
    start_id, extractor_id, code_id, end_id = (uuid4() for _ in range(4))
    captured_config = {}

    def fake_load_language_model(_service, model_config):
        captured_config.update(model_config)
        return FakeStructuredLLM()

    monkeypatch.setattr(LanguageModelService, "load_language_model", fake_load_language_model)

    graph = WorkflowConfig(
        account_id=uuid4(),
        name="parameter_extractor_route",
        description="从自然语言提取字段并交给下游代码节点",
        nodes=[
            {"id": str(start_id), "node_type": "start", "title": "用户输入", "inputs": [
                variable("query", {"type": "generated", "content": None}),
            ]},
            {
                "id": str(extractor_id), "node_type": "parameter_extractor", "title": "提取订单字段",
                "model_config": {
                    "provider": "ollama", "model": "gemma4:31b",
                    "parameters": {"temperature": 0, "max_tokens": 512},
                },
                "inputs": [variable("query", {"type": "ref", "content": {
                    "ref_node_id": str(start_id), "ref_var_name": "query"}})],
                "parameters": [
                    {"name": "city", "type": "select", "options": ["上海", "北京"], "required": True},
                    {"name": "priority", "type": "number", "required": True},
                ],
            },
            {
                "id": str(code_id), "node_type": "code", "title": "生成路由摘要",
                "code": "def main(params):\n    return {'summary': f\"{params['city']} / {params['priority']:.0f}\"}\n",
                "inputs": [
                    variable("city", {"type": "ref", "content": {
                        "ref_node_id": str(extractor_id), "ref_var_name": "city"}}),
                    variable("priority", {"type": "ref", "content": {
                        "ref_node_id": str(extractor_id), "ref_var_name": "priority"}}, "float"),
                ],
                "outputs": [variable("summary", {"type": "generated", "content": None})],
            },
            {"id": str(end_id), "node_type": "end", "title": "路由结果", "outputs": [
                variable("summary", {"type": "ref", "content": {
                    "ref_node_id": str(code_id), "ref_var_name": "summary"}}),
            ]},
        ],
        edges=[
            edge(start_id, "start", extractor_id, "parameter_extractor"),
            edge(extractor_id, "parameter_extractor", code_id, "code"),
            edge(code_id, "code", end_id, "end"),
        ],
    )

    assert Workflow(workflow_config=graph)._run(query="请把上海订单标记为优先处理") == {
        "summary": "上海 / 2",
    }
    assert captured_config["model"] == "gemma4:31b"


def test_variable_assigner_materializes_literal_and_reference_values():
    start_id, assigner_id, end_id = (uuid4() for _ in range(3))
    graph = WorkflowConfig(
        account_id=uuid4(),
        name="variable_assigner_route",
        description="把上游字段和固定值写入下游变量",
        nodes=[
            {"id": str(start_id), "node_type": "start", "title": "用户输入", "inputs": [
                variable("query", {"type": "generated", "content": None}),
            ]},
            {
                "id": str(assigner_id), "node_type": "variable_assigner", "title": "准备路由变量",
                "assignments": [
                    {"name": "source", "type": "string", "value": {"type": "literal", "content": "workflow"}},
                    {"name": "original_query", "type": "string", "value": {"type": "ref", "content": {
                        "ref_node_id": str(start_id), "ref_var_name": "query"}}},
                ],
            },
            {"id": str(end_id), "node_type": "end", "title": "变量结果", "outputs": [
                variable("source", {"type": "ref", "content": {
                    "ref_node_id": str(assigner_id), "ref_var_name": "source"}}),
                variable("original_query", {"type": "ref", "content": {
                    "ref_node_id": str(assigner_id), "ref_var_name": "original_query"}}),
            ]},
        ],
        edges=[
            edge(start_id, "start", assigner_id, "variable_assigner"),
            edge(assigner_id, "variable_assigner", end_id, "end"),
        ],
    )

    assert Workflow(workflow_config=graph)._run(query="请查询订单") == {
        "source": "workflow",
        "original_query": "请查询订单",
    }
