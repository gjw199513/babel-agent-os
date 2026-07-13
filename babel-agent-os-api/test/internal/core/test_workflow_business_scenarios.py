# pyright: reportArgumentType=false
"""Executable business-scenario matrix for the deterministic Workflow runtime.

These tests deliberately build complete ``WorkflowConfig`` graphs instead of
unit-calling node classes.  They protect the contracts a user sees in the
canvas: graph validation, data references, execution order, final outputs and
node debug traces must agree.
"""
from __future__ import annotations

import base64
from uuid import uuid4

import pytest

from internal.core.workflow import Workflow
from internal.core.workflow.entities.workflow_entity import WorkflowConfig


def variable(name, value, variable_type="string", *, required=True, meta=None):
    return {
        "name": name,
        "type": variable_type,
        "required": required,
        "value": value,
        "meta": meta or {},
    }


def edge(source, source_type, target, target_type, source_handle_id=None):
    return {
        "id": str(uuid4()),
        "source": str(source),
        "source_type": source_type,
        "source_handle_id": source_handle_id,
        "target": str(target),
        "target_type": target_type,
    }


def collect_results(workflow, inputs, config=None):
    results = []
    for chunk in workflow.stream(inputs, config=config):
        state = chunk[next(iter(chunk))]
        results.extend(state.get("node_results", []))
    return results


def test_customer_service_pipeline_extracts_json_and_renders_a_message():
    """客服场景：JSON 订单 -> 字段提取 -> 模板通知 -> 最终输出。"""
    start_id, extractor_id, template_id, end_id = (uuid4() for _ in range(4))
    graph = WorkflowConfig(
        account_id=uuid4(),
        name="customer_service_pipeline",
        description="从订单 JSON 中提取客户信息并生成确定性通知",
        nodes=[
            {"id": str(start_id), "node_type": "start", "title": "订单输入", "inputs": [
                variable("order_json", {"type": "generated", "content": None}, "string"),
            ]},
            {
                "id": str(extractor_id), "node_type": "field_extractor", "title": "提取客户姓名",
                "input_format": "json", "extraction_path": "$.customer.name", "array_handling": "first",
                "inputs": [variable("input", {"type": "ref", "content": {
                    "ref_node_id": str(start_id), "ref_var_name": "order_json"}})],
                "outputs": [variable("output", {"type": "generated", "content": None})],
            },
            {
                "id": str(template_id), "node_type": "template_transform", "title": "生成确认通知",
                "template": "{{ customer }}，您的订单已受理。",
                "inputs": [variable("customer", {"type": "ref", "content": {
                    "ref_node_id": str(extractor_id), "ref_var_name": "output"}})],
                "outputs": [variable("output", {"type": "generated", "content": None})],
            },
            {"id": str(end_id), "node_type": "end", "title": "通知输出", "outputs": [
                variable("message", {"type": "ref", "content": {
                    "ref_node_id": str(template_id), "ref_var_name": "output"}}),
            ]},
        ],
        edges=[
            edge(start_id, "start", extractor_id, "field_extractor"),
            edge(extractor_id, "field_extractor", template_id, "template_transform"),
            edge(template_id, "template_transform", end_id, "end"),
        ],
    )

    workflow = Workflow(workflow_config=graph)
    assert workflow._run(order_json='{"customer": {"name": "王小明"}}') == {
        "message": "王小明，您的订单已受理。",
    }
    trace = collect_results(workflow, {"order_json": '{"customer": {"name": "王小明"}}'})
    assert [item.status.value for item in trace] == ["succeeded", "succeeded", "succeeded", "succeeded"]


@pytest.mark.parametrize(
    ("amount", "expected_level"),
    [(1200, "high"), (200, "normal")],
    ids=["high-risk-branch", "default-branch"],
)
def test_risk_routing_chooses_one_conditional_path_then_runs_shared_review(amount, expected_level):
    """风控场景：条件节点选择一个路径，再进入单一的确定性审核动作。"""
    start_id, branch_id, review_id, end_id = (uuid4() for _ in range(4))
    high_handle, default_handle = str(uuid4()), str(uuid4())
    graph = WorkflowConfig(
        account_id=uuid4(),
        name="risk_routing_pipeline",
        description="按金额路由到审核动作，验证 IF 与 ELSE 均可执行",
        nodes=[
            {"id": str(start_id), "node_type": "start", "title": "交易输入", "inputs": [
                variable("amount", {"type": "generated", "content": None}, "int"),
            ]},
            {
                "id": str(branch_id), "node_type": "ifelse", "title": "判断交易风险",
                "inputs": [variable("amount", {"type": "ref", "content": {
                    "ref_node_id": str(start_id), "ref_var_name": "amount"}}, "int")],
                "outputs": [],
                "classes": [{
                    "variable_name": "amount", "condition_type": ">=", "value": "1000",
                    "branch_type": "if", "source_handle_id": high_handle,
                }],
                "else_source_handle_id": default_handle,
            },
            {
                "id": str(review_id), "node_type": "code", "title": "生成风控结论",
                "code": (
                    "def main(params):\n"
                    "    return {'level': 'high' if params['amount'] >= 1000 else 'normal'}\n"
                ),
                "inputs": [variable("amount", {"type": "ref", "content": {
                    "ref_node_id": str(start_id), "ref_var_name": "amount"}}, "int")],
                "outputs": [variable("level", {"type": "generated", "content": None})],
            },
            {"id": str(end_id), "node_type": "end", "title": "风控输出", "outputs": [
                variable("level", {"type": "ref", "content": {
                    "ref_node_id": str(review_id), "ref_var_name": "level"}}),
            ]},
        ],
        edges=[
            edge(start_id, "start", branch_id, "ifelse"),
            edge(branch_id, "ifelse", review_id, "code", high_handle),
            edge(branch_id, "ifelse", review_id, "code", default_handle),
            edge(review_id, "code", end_id, "end"),
        ],
    )

    trace = collect_results(Workflow(workflow_config=graph), {"amount": amount})
    review_results = [item for item in trace if item.node_data.id == review_id]
    assert len(review_results) == 1
    assert review_results[0].outputs["level"] == expected_level
    assert Workflow(workflow_config=graph)._run(amount=amount) == {"level": expected_level}


def test_variable_aggregator_uses_the_first_non_empty_fallback_value():
    """运营兜底场景：多个可选来源中选择第一个非空值。"""
    start_id, aggregator_id, end_id = (uuid4() for _ in range(3))
    graph = WorkflowConfig(
        account_id=uuid4(),
        name="fallback_aggregation_pipeline",
        description="选择人工覆盖值或默认文案，验证变量聚合节点",
        nodes=[
            {"id": str(start_id), "node_type": "start", "title": "文案输入", "inputs": [
                variable("manual_copy", {"type": "generated", "content": None}, "string", required=False),
                variable("default_copy", {"type": "generated", "content": None}, "string"),
            ]},
            {
                "id": str(aggregator_id), "node_type": "variable_aggregator", "title": "选择可用文案",
                "inputs": [
                    variable("manual_copy", {"type": "ref", "content": {
                        "ref_node_id": str(start_id), "ref_var_name": "manual_copy"}}),
                    variable("default_copy", {"type": "ref", "content": {
                        "ref_node_id": str(start_id), "ref_var_name": "default_copy"}}),
                ],
                "outputs": [variable("output", {"type": "generated", "content": None})],
            },
            {"id": str(end_id), "node_type": "end", "title": "文案输出", "outputs": [
                variable("copy", {"type": "ref", "content": {
                    "ref_node_id": str(aggregator_id), "ref_var_name": "output"}}),
            ]},
        ],
        edges=[
            edge(start_id, "start", aggregator_id, "variable_aggregator"),
            edge(aggregator_id, "variable_aggregator", end_id, "end"),
        ],
    )

    workflow = Workflow(workflow_config=graph)
    assert workflow._run(default_copy="系统默认文案") == {"copy": "系统默认文案"}
    assert workflow._run(manual_copy="人工确认文案", default_copy="系统默认文案") == {"copy": "人工确认文案"}


@pytest.mark.parametrize(
    ("selection_mode", "expected_round"),
    [("first", 0), ("min_score", 0), ("last", 2), ("max_score", 2)],
)
def test_fixed_count_loop_supports_explicit_selection_modes(selection_mode, expected_round):
    """候选生成场景：固定次数循环与 first/min/last/max 选择策略。"""
    start_id, loop_id, body_id, end_id = (uuid4() for _ in range(4))
    graph = WorkflowConfig(
        account_id=uuid4(),
        name=f"candidate_loop_{selection_mode}",
        description="固定次数生成候选，并按明确策略选择结果",
        nodes=[
            {"id": str(start_id), "node_type": "start", "title": "主题输入", "inputs": [
                variable("seed", {"type": "generated", "content": None}),
            ]},
            {
                "id": str(loop_id), "node_type": "loop_container", "title": "生成三个候选",
                "repeat_count": 3, "selection_mode": selection_mode, "score_path": "score",
                "inputs": [variable("seed", {"type": "ref", "content": {
                    "ref_node_id": str(start_id), "ref_var_name": "seed"}})],
                "outputs": [
                    variable("outputs", {"type": "generated", "content": None}, "list[object]"),
                    variable("selected", {"type": "generated", "content": None}, "object"),
                ],
            },
            {
                "id": str(body_id), "node_type": "code", "parent_id": str(loop_id), "title": "生成候选",
                "code": (
                    "def main(params):\n"
                    "    return {'result': {'round': params['index'], 'copy': params['seed']}, 'score': params['index']}\n"
                ),
                "inputs": [
                    variable("seed", {"type": "generated", "content": None}, meta={"runtime_context": "seed"}),
                    variable("index", {"type": "generated", "content": None}, "int", meta={"runtime_context": "index"}),
                ],
                "outputs": [
                    variable("result", {"type": "generated", "content": None}, "object"),
                    variable("score", {"type": "generated", "content": None}, "int"),
                ],
            },
            {"id": str(end_id), "node_type": "end", "title": "候选输出", "outputs": [
                variable("selected", {"type": "ref", "content": {
                    "ref_node_id": str(loop_id), "ref_var_name": "selected"}}, "object"),
            ]},
        ],
        edges=[
            edge(start_id, "start", loop_id, "loop_container"),
            edge(loop_id, "loop_container", end_id, "end"),
        ],
    )

    result = Workflow(workflow_config=graph)._run(seed="夏季上新")
    assert result["selected"]["round"] == expected_round
    assert result["selected"]["copy"] == "夏季上新"


def test_iteration_flattens_multiple_records_emitted_by_each_child_run():
    """数据拆分场景：每一项产出多条标签，并展平为一个稳定列表。"""
    start_id, iteration_id, body_id, end_id = (uuid4() for _ in range(4))
    graph = WorkflowConfig(
        account_id=uuid4(),
        name="tag_expansion_iteration",
        description="逐项展开商品标签，验证迭代体的列表输出与展平能力",
        nodes=[
            {"id": str(start_id), "node_type": "start", "title": "商品输入", "inputs": [
                variable("items", {"type": "generated", "content": None}, "list[object]"),
            ]},
            {
                "id": str(iteration_id), "node_type": "iteration_container", "title": "逐项展开标签",
                "flatten_output": True,
                "inputs": [variable("items", {"type": "ref", "content": {
                    "ref_node_id": str(start_id), "ref_var_name": "items"}}, "list[object]")],
                "outputs": [variable("outputs", {"type": "generated", "content": None}, "list[string]")],
            },
            {
                "id": str(body_id), "node_type": "code", "parent_id": str(iteration_id), "title": "提取单项标签",
                "code": "def main(params):\n    return {'result': params['item']['tags']}\n",
                "inputs": [variable("item", {"type": "generated", "content": None}, "object", meta={"runtime_context": "item"})],
                "outputs": [variable("result", {"type": "generated", "content": None}, "list[string]")],
            },
            {"id": str(end_id), "node_type": "end", "title": "标签输出", "outputs": [
                variable("tags", {"type": "ref", "content": {
                    "ref_node_id": str(iteration_id), "ref_var_name": "outputs"}}, "list[string]"),
            ]},
        ],
        edges=[
            edge(start_id, "start", iteration_id, "iteration_container"),
            edge(iteration_id, "iteration_container", end_id, "end"),
        ],
    )

    assert Workflow(workflow_config=graph)._run(items=[
        {"tags": ["新品", "图书"]}, {"tags": ["推荐"]},
    ]) == {"tags": ["新品", "图书", "推荐"]}


def test_http_data_pipeline_uses_mocked_transport_and_extracts_response(monkeypatch):
    """外部数据场景：HTTP 请求、返回 JSON、字段提取；不向真实网络发请求。"""
    class Response:
        status_code = 200
        text = '{"data": {"message": "库存充足"}}'

    seen = {}

    def fake_get(url, headers, params):
        seen.update({"url": url, "headers": headers, "params": params})
        return Response()

    monkeypatch.setattr(
        "internal.core.workflow.nodes.http_request.http_request_node.requests.get", fake_get,
    )
    start_id, request_id, extractor_id, end_id = (uuid4() for _ in range(4))
    graph = WorkflowConfig(
        account_id=uuid4(),
        name="inventory_http_pipeline",
        description="请求库存服务并提取确定性状态文本",
        nodes=[
            {"id": str(start_id), "node_type": "start", "title": "库存查询输入", "inputs": [
                variable("sku", {"type": "generated", "content": None}),
            ]},
            {
                "id": str(request_id), "node_type": "http_request", "title": "查询库存服务",
                "url": "https://inventory.example.test/status", "method": "get",
                "inputs": [variable("sku", {"type": "ref", "content": {
                    "ref_node_id": str(start_id), "ref_var_name": "sku"}}, meta={"type": "params"})],
                "outputs": [
                    variable("status_code", {"type": "generated", "content": None}, "int"),
                    variable("text", {"type": "generated", "content": None}),
                ],
            },
            {
                "id": str(extractor_id), "node_type": "field_extractor", "title": "提取库存状态",
                "input_format": "json", "extraction_path": "$.data.message", "array_handling": "first",
                "inputs": [variable("input", {"type": "ref", "content": {
                    "ref_node_id": str(request_id), "ref_var_name": "text"}})],
                "outputs": [variable("output", {"type": "generated", "content": None})],
            },
            {"id": str(end_id), "node_type": "end", "title": "库存输出", "outputs": [
                variable("message", {"type": "ref", "content": {
                    "ref_node_id": str(extractor_id), "ref_var_name": "output"}}),
            ]},
        ],
        edges=[
            edge(start_id, "start", request_id, "http_request"),
            edge(request_id, "http_request", extractor_id, "field_extractor"),
            edge(extractor_id, "field_extractor", end_id, "end"),
        ],
    )

    assert Workflow(workflow_config=graph)._run(sku="book-001") == {"message": "库存充足"}
    assert seen == {
        "url": "https://inventory.example.test/status",
        "headers": {},
        "params": {"sku": "book-001"},
    }


def test_image_composer_generates_a_real_png_data_url_for_preview():
    """可视化交付场景：由输入生成图片预览，不依赖浏览器或外部图片服务。"""
    start_id, composer_id, end_id = (uuid4() for _ in range(3))
    project = {
        "width": 240,
        "height": 120,
        "background": "#ffffff",
        "elements": [{"id": "headline", "role": "text", "name": "title"}],
        "canvas": {"objects": [
            {"type": "rect", "left": 0, "top": 0, "width": 240, "height": 120, "fill": "#f3f4f6"},
            {"type": "textbox", "composerRole": "text", "composerId": "headline", "left": 18, "top": 35,
             "width": 200, "fontSize": 24, "fill": "#111827"},
        ]},
    }
    graph = WorkflowConfig(
        account_id=uuid4(),
        name="image_preview_pipeline",
        description="将确定性文本渲染为图片预览文件",
        nodes=[
            {"id": str(start_id), "node_type": "start", "title": "标题输入", "inputs": [
                variable("title", {"type": "generated", "content": None}),
            ]},
            {
                "id": str(composer_id), "node_type": "image_composer", "title": "渲染图片预览",
                "project": project,
                "inputs": [variable("title", {"type": "ref", "content": {
                    "ref_node_id": str(start_id), "ref_var_name": "title"}})],
                "outputs": [variable("data", {"type": "generated", "content": None}, "file")],
            },
            {"id": str(end_id), "node_type": "end", "title": "预览输出", "outputs": [
                variable("preview", {"type": "ref", "content": {
                    "ref_node_id": str(composer_id), "ref_var_name": "data"}}, "file"),
            ]},
        ],
        edges=[
            edge(start_id, "start", composer_id, "image_composer"),
            edge(composer_id, "image_composer", end_id, "end"),
        ],
    )

    output = Workflow(workflow_config=graph)._run(title="夏季上新")
    preview = output["preview"]
    assert preview["mime_type"] == "image/png"
    assert preview["data"].startswith("data:image/png;base64,")
    assert base64.b64decode(preview["data"].split(",", 1)[1]).startswith(b"\x89PNG\r\n\x1a\n")
