# pyright: reportArgumentType=false
from __future__ import annotations

from uuid import uuid4

import pytest

from internal.exception import FailException, ValidateErrorException
from internal.core.workflow import Workflow
from internal.core.workflow.entities.workflow_entity import WorkflowConfig
from internal.service.spec_to_graph_service import SpecToGraphService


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


def collect_results(workflow, inputs, config=None):
    results = []
    for chunk in workflow.stream(inputs, config=config):
        state = chunk[next(iter(chunk))]
        results.extend(state.get("node_results", []))
    return results


def test_workflow_rejects_agent_node_type_to_preserve_deterministic_runtime():
    with pytest.raises(ValidateErrorException):
        WorkflowConfig(
            account_id=uuid4(),
            name="deterministic_workflow",
            description="ordinary workflows cannot include autonomous agent nodes",
            nodes=[{"id": str(uuid4()), "node_type": "agent", "title": "不应存在的 Agent"}],
            edges=[{"id": str(uuid4()), "source": str(uuid4()), "target": str(uuid4())}],
        )


def test_loop_container_runs_five_times_and_selects_highest_score():
    compiler = object.__new__(SpecToGraphService)
    spec = {
        "input_source": "文案主题",
        "expected_output": "五个候选中的最佳文案",
        "key_steps": ["循环 5 次生成候选，并从结果中选择最佳项"],
        "execution_details": {},
    }
    summaries = compiler._build_node_summaries(spec)
    assert any(item["workflow_node_type"] == "loop_container" for item in summaries)
    draft_graph = compiler._build_draft_graph(summaries, {})
    graph = WorkflowConfig(
        account_id=uuid4(),
        name="loop_container_case",
        description="SOP compiler loop candidate runtime case",
        nodes=draft_graph["nodes"],
        edges=draft_graph["edges"],
    )
    loop_id = next(node["id"] for node in draft_graph["nodes"] if node["node_type"] == "loop_container")
    results = collect_results(Workflow(workflow_config=graph), {"input": "文案"})
    loop_result = next(item for item in results if str(item.node_data.id) == str(loop_id))
    assert loop_result.status.value == "succeeded"
    assert len(loop_result.outputs["outputs"]) == 5
    assert loop_result.outputs["selected"] == {
        "candidate": "文案", "score": 4, "iteration": 5,
        "operation": "循环 5 次生成候选，并从结果中选择最佳项",
    }


def test_sop_compiler_only_emits_human_gate_for_external_side_effects():
    """Mentioning review is not enough; the gate protects an external action."""
    compiler = object.__new__(SpecToGraphService)

    pure_spec = {
        "input_source": "客户工单文本",
        "expected_output": "是否需要人工确认及回复草稿",
        "key_steps": ["判断是否需要人工确认", "生成客服回复草稿"],
        "execution_details": {},
    }
    pure_nodes = compiler._build_node_summaries(pure_spec)
    assert not any(
        node["workflow_node_type"] == "human_in_loop" for node in pure_nodes
    )

    side_effect_spec = {
        **pure_spec,
        "key_steps": ["人工确认后发送邮件给客户"],
    }
    side_effect_nodes = compiler._build_node_summaries(side_effect_spec)
    gates = [
        node for node in side_effect_nodes
        if node["workflow_node_type"] == "human_in_loop"
    ]
    assert len(gates) == 1
    assert gates[0]["implementation"]["action_summary"] == "人工确认后发送邮件给客户"


def test_loop_container_repeats_fixed_count_even_when_seed_is_a_list():
    """循环是按次数重复；列表逐项处理只能由 iteration_container 承担。"""
    start_id, loop_id, body_id, end_id = (uuid4() for _ in range(4))
    graph = WorkflowConfig(
        account_id=uuid4(),
        name="fixed_count_loop_case",
        description="固定次数循环不能隐式退化为列表迭代",
        nodes=[
            {"id": str(start_id), "node_type": "start", "title": "候选池", "inputs": [
                variable("candidates", {"type": "generated", "content": None}, "list[object]"),
            ]},
            {"id": str(loop_id), "node_type": "loop_container", "title": "重复打分", "repeat_count": 5,
             "selection_mode": "max_score",
             "inputs": [variable("seed", {"type": "ref", "content": {
                 "ref_node_id": str(start_id), "ref_var_name": "candidates"}}, "list[object]")],
             "outputs": [
                 variable("outputs", {"type": "generated", "content": None}, "list[object]"),
                 variable("selected", {"type": "generated", "content": None}, "object"),
             ]},
            {"id": str(body_id), "node_type": "code", "parent_id": str(loop_id), "title": "每轮打分",
             "code": (
                 "def main(params):\n"
                 "    return {'result': {'round': params['index'], 'seed_size': len(params['seed'])}, "
                 "'score': params['index']}\n"
             ),
             "inputs": [
                 {**variable("seed", {"type": "generated", "content": None}, "list[object]"), "meta": {"runtime_context": "seed"}},
                 {**variable("index", {"type": "generated", "content": None}, "int"), "meta": {"runtime_context": "index"}},
             ],
             "outputs": [
                 variable("result", {"type": "generated", "content": None}, "object"),
                 variable("score", {"type": "generated", "content": None}, "int"),
             ]},
            {"id": str(end_id), "node_type": "end", "title": "循环结果", "outputs": [
                variable("selected", {"type": "ref", "content": {
                    "ref_node_id": str(loop_id), "ref_var_name": "selected"}}, "object"),
            ]},
        ],
        edges=[
            edge(start_id, "start", loop_id, "loop_container"),
            edge(loop_id, "loop_container", end_id, "end"),
        ],
    )

    trace_results = collect_results(Workflow(workflow_config=graph), {
        "candidates": [{"sku": "A"}, {"sku": "B"}],
    })
    loop_trace = next(item for item in trace_results if item.node_data.id == loop_id)
    assert loop_trace.status.value == "succeeded", loop_trace.error
    assert loop_trace.outputs["selected"] == {"round": 4, "seed_size": 2, "score": 4}
    result = Workflow(workflow_config=graph)._run(candidates=[{"sku": "A"}, {"sku": "B"}])
    assert result == {"selected": {"round": 4, "seed_size": 2, "score": 4}}
    loop_result = loop_trace
    assert [item["round"] for item in loop_result.outputs["outputs"]] == [0, 1, 2, 3, 4]


def test_sop_compiler_emits_local_iteration_and_loop_body_dsl():
    """A real SOP distinguishes the two local-container forms in its DSL."""
    compiler = object.__new__(SpecToGraphService)
    spec = {
        "goal": "将商品列表转成可确认的逐项审核结果",
        "input_source": "用户提交的商品 JSON 列表",
        "expected_output": "逐项审核结果和五轮候选中的最佳方案",
        "key_steps": [
            "迭代商品列表，逐项生成审核结果",
            "循环 5 次生成候选，并从结果中选择最佳项",
            "格式化输出最终审核报告",
        ],
        "execution_details": {},
    }
    summaries = compiler._build_node_summaries(spec)
    types = [item["workflow_node_type"] for item in summaries]
    assert "iteration_container" in types
    assert "loop_container" in types

    draft_graph = compiler._build_draft_graph(summaries, {})
    containers = [
        node for node in draft_graph["nodes"]
        if node["node_type"] in {"iteration_container", "loop_container"}
    ]
    assert len(containers) == 2
    assert all(
        any(child.get("parent_id") == container["id"] for child in draft_graph["nodes"])
        for container in containers
    )
    assert not any(
        node["node_type"] in {"loop_start", "loop_end", "iteration_start", "iteration_end"}
        for node in draft_graph["nodes"]
    )
    validation = compiler._validate_graph_candidate({
        "stage_results": {
            "graph_compiler": {
                "preflight": {"recognized": spec},
                "spec": spec,
                "mermaid": compiler._build_mermaid(summaries),
                "node_summaries": summaries,
                "draft_graph": draft_graph,
            }
        }
    })
    assert validation["runnable"] is True

    iteration_only_spec = {
        **spec,
        "key_steps": [
            "迭代商品列表，逐项生成审核结果",
            "格式化输出最终审核报告",
        ],
    }
    iteration_graph = compiler._build_draft_graph(
        compiler._build_node_summaries(iteration_only_spec), {}
    )
    iteration_node = next(
        node for node in iteration_graph["nodes"]
        if node["node_type"] == "iteration_container"
    )
    formatter_node = next(
        node for node in iteration_graph["nodes"]
        if node["node_type"] == "code" and node.get("parent_id") is None
    )
    assert formatter_node["inputs"][0]["type"] == "list[object]"
    assert formatter_node["inputs"][0]["value"]["content"]["ref_node_id"] == iteration_node["id"]
    workflow = Workflow(workflow_config=WorkflowConfig(
        account_id=uuid4(),
        name="sop_iteration_loop_case",
        description="由 SOP 编译出的迭代体与代码组合",
        nodes=iteration_graph["nodes"],
        edges=iteration_graph["edges"],
    ))
    result = workflow._run(input=[{"sku": "A"}, {"sku": "B"}])
    assert isinstance(result["result"], list)
    assert [item["iteration"] for item in result["result"]] == [1, 2]
    assert result["result"][0]["candidate"] == {"sku": "A"}


def test_iteration_body_child_canvas_executes_a_complete_product_review_workflow():
    """A persisted iteration body must run real child nodes and return usable parent outputs.

    Business case: score each incoming product, create a publication decision in
    the child canvas, select the highest-scoring product, then build the final
    publication plan in the root workflow.
    """
    start_id, loop_id, plan_id, end_id = (uuid4() for _ in range(4))
    loop_start_id, score_id, decision_id, loop_end_id = (uuid4() for _ in range(4))
    products = [
        {"sku": "book-001", "title": "Python 入门", "quality": 72, "stock": 40},
        {"sku": "book-002", "title": "工作流实战", "quality": 91, "stock": 12},
        {"sku": "book-003", "title": "提示词工程", "quality": 84, "stock": 0},
    ]
    graph = WorkflowConfig(
        account_id=uuid4(),
        name="product_review_loop_case",
        description="批量审核商品，循环体内评分并生成发布建议，外层输出最终发布计划",
        nodes=[
            {"id": str(start_id), "node_type": "start", "title": "商品输入", "inputs": [
                variable("products", {"type": "generated", "content": None}, "list[object]"),
            ]},
            {
                "id": str(loop_id), "node_type": "iteration_container", "title": "逐项审核商品",
                "inputs": [variable("items", {"type": "ref", "content": {
                    "ref_node_id": str(start_id), "ref_var_name": "products"}}, "list[object]")],
                "outputs": [
                    variable("outputs", {"type": "generated", "content": None}, "list[object]"),
                ],
            },
            {
                "id": str(plan_id), "node_type": "code", "title": "生成发布计划",
                "code": (
                    "def main(params):\n"
                        "    best = max(params['reviews'], key=lambda item: item['score'])\n"
                    "    return {'publish_plan': {'reviewed_count': len(params['reviews']), "
                    "'selected_sku': best['sku'], 'title': best['title'], "
                    "'score': best['score'], 'action': best['recommendation']}}\n"
                ),
                "inputs": [
                    variable("reviews", {"type": "ref", "content": {
                        "ref_node_id": str(loop_id), "ref_var_name": "outputs"}}, "list[object]"),
                ],
                "outputs": [variable("publish_plan", {"type": "generated", "content": None}, "object")],
            },
            {"id": str(end_id), "node_type": "end", "title": "发布计划输出", "outputs": [
                variable("publish_plan", {"type": "ref", "content": {
                    "ref_node_id": str(plan_id), "ref_var_name": "publish_plan"}}, "object"),
            ]},
            {
                    "id": str(loop_start_id), "node_type": "iteration_start", "parent_id": str(loop_id),
                "title": "当前商品", "inputs": [
                    variable("item", {"type": "generated", "content": None}, "object"),
                    variable("index", {"type": "generated", "content": None}, "int"),
                    variable("seed", {"type": "generated", "content": None}, "list[object]"),
                    variable("parent_inputs", {"type": "generated", "content": None}, "map"),
                ],
            },
            {
                "id": str(score_id), "node_type": "code", "parent_id": str(loop_id),
                "title": "计算商品评分",
                "code": (
                    "def main(params):\n"
                    "    product = params['product']\n"
                    "    score = product['quality'] + min(product['stock'], 20)\n"
                    "    return {'candidate': {'sku': product['sku'], 'title': product['title'], "
                    "'score': score, 'stock': product['stock'], 'iteration': params['index'] + 1}}\n"
                ),
                "inputs": [
                    variable("product", {"type": "ref", "content": {
                        "ref_node_id": str(loop_start_id), "ref_var_name": "item"}}, "object"),
                    variable("index", {"type": "ref", "content": {
                        "ref_node_id": str(loop_start_id), "ref_var_name": "index"}}, "int"),
                ],
                "outputs": [variable("candidate", {"type": "generated", "content": None}, "object")],
            },
            {
                "id": str(decision_id), "node_type": "code", "parent_id": str(loop_id),
                "title": "生成审核结论",
                "code": (
                    "def main(params):\n"
                    "    candidate = params['candidate']\n"
                    "    recommendation = 'publish' if candidate['stock'] > 0 and candidate['score'] >= 90 else 'hold'\n"
                    "    return {'result': {'sku': candidate['sku'], 'title': candidate['title'], "
                    "'score': candidate['score'], 'recommendation': recommendation, "
                    "'iteration': candidate['iteration']}, 'score': candidate['score']}\n"
                ),
                "inputs": [variable("candidate", {"type": "ref", "content": {
                    "ref_node_id": str(score_id), "ref_var_name": "candidate"}}, "object")],
                "outputs": [
                    variable("result", {"type": "generated", "content": None}, "object"),
                    variable("score", {"type": "generated", "content": None}, "float"),
                ],
            },
            {
                    "id": str(loop_end_id), "node_type": "iteration_end", "parent_id": str(loop_id),
                "title": "单项审核结果", "outputs": [
                    variable("result", {"type": "ref", "content": {
                        "ref_node_id": str(decision_id), "ref_var_name": "result"}}, "object"),
                    variable("score", {"type": "ref", "content": {
                        "ref_node_id": str(decision_id), "ref_var_name": "score"}}, "float"),
                ],
            },
        ],
        edges=[
                edge(start_id, "start", loop_id, "iteration_container"),
                edge(loop_id, "iteration_container", plan_id, "code"),
            edge(plan_id, "code", end_id, "end"),
                edge(loop_start_id, "iteration_start", score_id, "code"),
            edge(score_id, "code", decision_id, "code"),
                edge(decision_id, "code", loop_end_id, "iteration_end"),
        ],
    )

    workflow = Workflow(workflow_config=graph)
    result = workflow._run(products=products)
    assert result == {
        "publish_plan": {
            "reviewed_count": 3,
            "selected_sku": "book-002",
            "title": "工作流实战",
            "score": 103,
            "action": "publish",
        },
    }

    node_results = collect_results(workflow, {"products": products})
    loop_result = next(item for item in node_results if item.node_data.id == loop_id)
    assert loop_result.status.value == "succeeded"
    assert [item["sku"] for item in loop_result.outputs["outputs"]] == [
        "book-001", "book-002", "book-003",
    ]
    assert sum(item.node_data.id == score_id for item in node_results) == 3
    assert sum(item.node_data.id == decision_id for item in node_results) == 3
    assert sum(item.node_data.id == loop_end_id for item in node_results) == 3
    assert not [item for item in node_results if item.status.value == "failed"]
    plan_result = next(item for item in node_results if item.node_data.id == plan_id)
    end_result = next(item for item in node_results if item.node_data.id == end_id)
    assert plan_result.outputs["publish_plan"]["selected_sku"] == "book-002"
    assert end_result.outputs == result


def test_loop_container_rejects_nested_loop_children():
    compiler = object.__new__(SpecToGraphService)
    draft_graph = compiler._build_draft_graph(compiler._build_node_summaries({
        "input_source": "主题",
        "expected_output": "候选",
        "key_steps": ["循环 2 次生成候选"],
        "execution_details": {},
    }), {})
    child = next(node for node in draft_graph["nodes"] if node["node_type"] == "code")
    child["node_type"] = "loop_container"
    child["title"] = "不允许嵌套的循环"
    for item in draft_graph["edges"]:
        if item["target"] == child["id"]:
            item["target_type"] = "loop_container"
        if item["source"] == child["id"]:
            item["source_type"] = "loop_container"
    with pytest.raises(ValidateErrorException):
        WorkflowConfig(
            account_id=uuid4(),
            name="nested_loop_case",
            description="loop bodies must stay single-level",
            nodes=draft_graph["nodes"],
            edges=draft_graph["edges"],
        )


def test_iteration_container_runs_one_local_body_for_each_input_item():
    """迭代体逐项执行本地子图，且不依赖任何外部已发布工作流。"""
    start_id, iteration_id, end_id = (uuid4() for _ in range(3))
    body_start_id, classify_id, body_end_id = (uuid4() for _ in range(3))
    graph = WorkflowConfig(
        account_id=uuid4(),
        name="product_iteration_body_case",
        description="逐项分类商品的迭代体真实运行用例",
        nodes=[
            {"id": str(start_id), "node_type": "start", "title": "商品批次", "inputs": [
                variable("products", {"type": "generated", "content": None}, "list[object]"),
            ]},
            {
                "id": str(iteration_id), "node_type": "iteration_container", "title": "逐项商品分类",
                "inputs": [variable("items", {"type": "ref", "content": {
                    "ref_node_id": str(start_id), "ref_var_name": "products"}}, "list[object]")],
                "outputs": [variable("outputs", {"type": "generated", "content": None}, "list[object]")],
                "parallelism": 1,
            },
            {"id": str(end_id), "node_type": "end", "title": "分类结果", "outputs": [
                variable("outputs", {"type": "ref", "content": {
                    "ref_node_id": str(iteration_id), "ref_var_name": "outputs"}}, "list[object]"),
            ]},
            {
                "id": str(body_start_id), "node_type": "iteration_start", "parent_id": str(iteration_id),
                "title": "当前商品", "inputs": [
                    variable("item", {"type": "generated", "content": None}, "object"),
                    variable("index", {"type": "generated", "content": None}, "int"),
                    variable("items", {"type": "generated", "content": None}, "list[object]"),
                    variable("parent_inputs", {"type": "generated", "content": None}, "map"),
                ],
            },
            {
                "id": str(classify_id), "node_type": "code", "parent_id": str(iteration_id),
                "title": "标记库存状态",
                "code": (
                    "def main(params):\n"
                    "    item = params['item']\n"
                    "    return {'result': {'sku': item['sku'], 'index': params['index'], "
                    "'status': 'available' if item['stock'] > 0 else 'out_of_stock'}}\n"
                ),
                "inputs": [
                    variable("item", {"type": "ref", "content": {
                        "ref_node_id": str(body_start_id), "ref_var_name": "item"}}, "object"),
                    variable("index", {"type": "ref", "content": {
                        "ref_node_id": str(body_start_id), "ref_var_name": "index"}}, "int"),
                ],
                "outputs": [variable("result", {"type": "generated", "content": None}, "object")],
            },
            {
                "id": str(body_end_id), "node_type": "iteration_end", "parent_id": str(iteration_id),
                "title": "单项分类结果", "outputs": [
                    variable("result", {"type": "ref", "content": {
                        "ref_node_id": str(classify_id), "ref_var_name": "result"}}, "object"),
                ],
            },
        ],
        edges=[
            edge(start_id, "start", iteration_id, "iteration_container"),
            edge(iteration_id, "iteration_container", end_id, "end"),
            edge(body_start_id, "iteration_start", classify_id, "code"),
            edge(classify_id, "code", body_end_id, "iteration_end"),
        ],
    )

    workflow = Workflow(workflow_config=graph)
    products = [{"sku": "A", "stock": 3}, {"sku": "B", "stock": 0}]
    result = workflow._run(products=products)

    assert result == {"outputs": [
        {"sku": "A", "index": 0, "status": "available"},
        {"sku": "B", "index": 1, "status": "out_of_stock"},
    ]}
    node_results = collect_results(workflow, {"products": products})
    iteration_result = next(item for item in node_results if item.node_data.id == iteration_id)
    assert iteration_result.status.value == "succeeded"
    assert iteration_result.outputs == result
    assert sum(item.node_data.id == classify_id for item in node_results) == 2


def test_iteration_body_uses_canvas_boundaries_without_start_or_end_nodes():
    """The local canvas border is the executable entry/exit for new iterations."""
    start_id, iteration_id, classify_id, end_id = (uuid4() for _ in range(4))
    graph = WorkflowConfig(
        account_id=uuid4(),
        name="implicit_iteration_canvas_case",
        description="迭代体不保存开始结束节点，直接以画布边界执行子图",
        nodes=[
            {"id": str(start_id), "node_type": "start", "title": "商品批次", "inputs": [
                variable("products", {"type": "generated", "content": None}, "list[object]"),
            ]},
            {
                "id": str(iteration_id), "node_type": "iteration_container", "title": "逐项分类",
                "inputs": [variable("items", {"type": "ref", "content": {
                    "ref_node_id": str(start_id), "ref_var_name": "products"}}, "list[object]")],
                "outputs": [variable("outputs", {"type": "generated", "content": None}, "list[object]")],
                "body_position": {"x": 680, "y": 420},
            },
            {
                "id": str(classify_id), "node_type": "code", "parent_id": str(iteration_id),
                "title": "分类商品",
                "code": (
                    "def main(params):\n"
                    "    item = params['item']\n"
                    "    return {'result': {'sku': item['sku'], 'index': params['index'], "
                    "'status': 'available' if item['stock'] > 0 else 'out_of_stock'}}\n"
                ),
                "inputs": [
                    {**variable("item", {"type": "generated", "content": None}, "object"), "meta": {"runtime_context": "item"}},
                    {**variable("index", {"type": "generated", "content": None}, "int"), "meta": {"runtime_context": "index"}},
                ],
                "outputs": [variable("result", {"type": "generated", "content": None}, "object")],
            },
            {"id": str(end_id), "node_type": "end", "title": "分类输出", "outputs": [
                variable("outputs", {"type": "ref", "content": {
                    "ref_node_id": str(iteration_id), "ref_var_name": "outputs"}}, "list[object]"),
            ]},
        ],
        edges=[
            edge(start_id, "start", iteration_id, "iteration_container"),
            edge(iteration_id, "iteration_container", end_id, "end"),
        ],
    )

    result = Workflow(workflow_config=graph)._run(products=[
        {"sku": "A", "stock": 3}, {"sku": "B", "stock": 0},
    ])
    assert result == {"outputs": [
        {"sku": "A", "index": 0, "status": "available"},
        {"sku": "B", "index": 1, "status": "out_of_stock"},
    ]}
    assert all(node.node_type.value not in {"iteration_start", "iteration_end"} for node in graph.nodes)


def test_empty_loop_body_is_reported_as_a_runtime_failure_instead_of_fake_success():
    """A newly created but still empty loop body must never produce fake outputs."""
    start_id, loop_id, end_id = (uuid4() for _ in range(3))
    graph = WorkflowConfig(
        account_id=uuid4(),
        name="empty_loop_body_case",
        description="空循环体在草稿阶段可保存，但运行阶段必须明确失败",
        nodes=[
            {"id": str(start_id), "node_type": "start", "title": "输入", "inputs": [
                variable("seed", {"type": "generated", "content": None}),
            ]},
            {"id": str(loop_id), "node_type": "loop_container", "title": "空循环体",
             "repeat_count": 2,
             "inputs": [variable("seed", {"type": "ref", "content": {
                 "ref_node_id": str(start_id), "ref_var_name": "seed"}})],
             "outputs": [
                 variable("outputs", {"type": "generated", "content": None}, "list[object]"),
                 variable("selected", {"type": "generated", "content": None}, "object"),
             ]},
            {"id": str(end_id), "node_type": "end", "title": "输出", "outputs": [
                variable("outputs", {"type": "ref", "content": {
                    "ref_node_id": str(loop_id), "ref_var_name": "outputs"}}, "list[object]"),
            ]},
        ],
        edges=[
            edge(start_id, "start", loop_id, "loop_container"),
            edge(loop_id, "loop_container", end_id, "end"),
        ],
    )

    workflow = Workflow(workflow_config=graph)
    results = collect_results(workflow, {"seed": "brief"})
    loop_result = next(item for item in results if item.node_data.id == loop_id)
    assert loop_result.status.value == "failed"
    assert "缺少可执行的子画布" in loop_result.error
    with pytest.raises(FailException, match="空循环体"):
        workflow._run(seed="brief")


def test_iteration_child_failure_stops_parent_runtime_and_preserves_debug_trace():
    """A failed child must fail the parent item instead of leaking a default value downstream."""
    start_id, iteration_id, body_id, end_id = (uuid4() for _ in range(4))
    graph = WorkflowConfig(
        account_id=uuid4(),
        name="iteration_failure_case",
        description="迭代体内部代码异常要阻止后续工作流继续作为成功处理",
        nodes=[
            {"id": str(start_id), "node_type": "start", "title": "输入商品", "inputs": [
                variable("products", {"type": "generated", "content": None}, "list[object]"),
            ]},
            {"id": str(iteration_id), "node_type": "iteration_container", "title": "逐项失败测试",
             "inputs": [variable("items", {"type": "ref", "content": {
                 "ref_node_id": str(start_id), "ref_var_name": "products"}}, "list[object]")],
             "outputs": [variable("outputs", {"type": "generated", "content": None}, "list[object]")]},
            {"id": str(body_id), "node_type": "code", "parent_id": str(iteration_id), "title": "故障节点",
             "code": "def main(params):\n    return {'result': 1 / 0}\n",
             "inputs": [{**variable("item", {"type": "generated", "content": None}, "object"),
                         "meta": {"runtime_context": "item"}}],
             "outputs": [variable("result", {"type": "generated", "content": None}, "object")]},
            {"id": str(end_id), "node_type": "end", "title": "输出", "outputs": [
                variable("outputs", {"type": "ref", "content": {
                    "ref_node_id": str(iteration_id), "ref_var_name": "outputs"}}, "list[object]"),
            ]},
        ],
        edges=[
            edge(start_id, "start", iteration_id, "iteration_container"),
            edge(iteration_id, "iteration_container", end_id, "end"),
        ],
    )

    workflow = Workflow(workflow_config=graph)
    results = collect_results(workflow, {"products": [{"sku": "A"}]})
    iteration_result = next(item for item in results if item.node_data.id == iteration_id)
    child_result = next(item for item in results if item.node_data.id == body_id)
    assert child_result.status.value == "failed"
    assert iteration_result.status.value == "failed"
    assert "故障节点" in iteration_result.error
    with pytest.raises(FailException, match="逐项失败测试"):
        workflow._run(products=[{"sku": "A"}])


def test_empty_iteration_list_returns_a_deterministic_empty_result_without_running_the_body():
    """An empty list is valid input and should not fabricate a body execution."""
    start_id, iteration_id, body_id, end_id = (uuid4() for _ in range(4))
    graph = WorkflowConfig(
        account_id=uuid4(),
        name="empty_iteration_case",
        description="空列表迭代应确定性返回空数组",
        nodes=[
            {"id": str(start_id), "node_type": "start", "title": "输入", "inputs": [
                variable("items", {"type": "generated", "content": None}, "list[object]"),
            ]},
            {"id": str(iteration_id), "node_type": "iteration_container", "title": "空列表迭代",
             "inputs": [variable("items", {"type": "ref", "content": {
                 "ref_node_id": str(start_id), "ref_var_name": "items"}}, "list[object]")],
             "outputs": [variable("outputs", {"type": "generated", "content": None}, "list[object]")]},
            {"id": str(body_id), "node_type": "code", "parent_id": str(iteration_id), "title": "不应执行",
             "code": "def main(params):\n    return {'result': {'unexpected': True}}\n",
             "inputs": [{**variable("item", {"type": "generated", "content": None}, "object"),
                         "meta": {"runtime_context": "item"}}],
             "outputs": [variable("result", {"type": "generated", "content": None}, "object")]},
            {"id": str(end_id), "node_type": "end", "title": "输出", "outputs": [
                variable("outputs", {"type": "ref", "content": {
                    "ref_node_id": str(iteration_id), "ref_var_name": "outputs"}}, "list[object]"),
            ]},
        ],
        edges=[
            edge(start_id, "start", iteration_id, "iteration_container"),
            edge(iteration_id, "iteration_container", end_id, "end"),
        ],
    )

    workflow = Workflow(workflow_config=graph)
    assert workflow._run(items=[]) == {"outputs": []}
    results = collect_results(workflow, {"items": []})
    assert not any(item.node_data.id == body_id for item in results)


def _human_gate_graph():
    start_id, human_id, code_id, end_id = uuid4(), uuid4(), uuid4(), uuid4()
    config = WorkflowConfig(
        account_id=uuid4(),
        name="human_gate_case",
        description="require a human approval before an external action",
        nodes=[
            {"id": str(start_id), "node_type": "start", "title": "输入", "inputs": [
                variable("document", {"type": "generated", "content": "待发送文件"})
            ]},
            {
                "id": str(human_id), "node_type": "human_in_loop", "title": "确认发送",
                "prompt": "将向外部系统发送文件，是否确认？", "action_summary": "发送文件",
                "inputs": [variable("document", {"type": "ref", "content": {
                    "ref_node_id": str(start_id), "ref_var_name": "document"}})],
            },
            {
                "id": str(code_id), "node_type": "code", "title": "执行发送",
                "code": "def main(params):\n    return {'output': {'sent': True, 'document': params['input']['document']}}\n",
                "inputs": [variable("input", {"type": "ref", "content": {
                    "ref_node_id": str(human_id), "ref_var_name": "payload"}}, "object")],
                "outputs": [variable("output", {"type": "generated", "content": None}, "object")],
            },
            {"id": str(end_id), "node_type": "end", "title": "结束", "outputs": []},
        ],
        edges=[
            edge(start_id, "start", human_id, "human_in_loop"),
            edge(human_id, "human_in_loop", code_id, "code"),
            edge(code_id, "code", end_id, "end"),
        ],
    )
    return config, human_id, code_id


def test_human_in_loop_blocks_side_effect_without_decision():
    graph, human_id, code_id = _human_gate_graph()
    workflow = Workflow(workflow_config=graph)
    results = collect_results(workflow, {"document": "待发送文件"})
    human_result = next(item for item in results if str(item.node_data.id) == str(human_id))
    assert human_result.status.value == "waiting"
    assert human_result.outputs["request"]["action_summary"] == "发送文件"
    assert not any(str(item.node_data.id) == str(code_id) for item in results)
    with pytest.raises(FailException, match="等待人工确认：发送文件"):
        workflow._run(document="待发送文件")


def test_human_in_loop_continues_only_after_explicit_approval():
    graph, human_id, code_id = _human_gate_graph()
    results = collect_results(
        Workflow(workflow_config=graph),
        {"document": "待发送文件"},
        config={"configurable": {"human_decisions": {str(human_id): {"approved": True}}}},
    )
    human_result = next(item for item in results if str(item.node_data.id) == str(human_id))
    code_result = next(item for item in results if str(item.node_data.id) == str(code_id))
    assert human_result.status.value == "succeeded"
    assert code_result.outputs["output"] == {"sent": True, "document": "待发送文件"}


def test_human_in_loop_explicit_cancel_ends_without_running_side_effect():
    graph, human_id, code_id = _human_gate_graph()
    results = collect_results(
        Workflow(workflow_config=graph),
        {"document": "待发送文件"},
        config={"configurable": {"human_decisions": {str(human_id): {"approved": False}}}},
    )
    human_result = next(item for item in results if str(item.node_data.id) == str(human_id))
    assert human_result.status.value == "succeeded"
    assert human_result.outputs["approved"] is False
    assert human_result.outputs["decision"] == "cancelled"
    assert not any(str(item.node_data.id) == str(code_id) for item in results)
