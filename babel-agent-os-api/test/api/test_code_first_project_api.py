#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Three different Code-first projects must pass the complete HTML-to-Workflow path."""

import re
from collections.abc import Callable
from typing import cast

import pytest

from internal.core.agentos.code_first_project import build_contract, materialize_project, run_system_acceptance, workflow_code_from_project
from internal.core.workflow import Workflow as WorkflowTool
from internal.core.workflow.entities.workflow_entity import WorkflowConfig


def _finish_clarification(client, project_id: str, answers: list[str]):
    assert 1 <= len(answers) <= 5
    response = None
    for answer in answers:
        response = client.post(f"/agentos/code-projects/{project_id}/messages", json={"message": answer})
        assert response.status_code == 200
    assert response is not None
    return response.json["data"]


@pytest.mark.parametrize(
    ("payload", "answers", "inputs", "expected"),
    [
        (
            {"name": "平均值计算器", "requirement": "计算一组金额的平均值和统计结果"},
            [
                "供财务同事快速核对一批订单金额。",
                "输入金额数组，以及 average、sum 或 count 这类统计操作。",
                "输出计算值、参与计算的数量和所用操作。",
                "只接受数字金额，平均值保留正常的小数精度；空数组、非数字和未知操作必须返回明确错误。",
                "用 12、18、30 计算平均值时应得到 20 和数量 3。",
            ],
            {"numbers": [12, 18, 30], "operation": "average"},
            {"value": 20.0, "count": 3, "operation": "average"},
        ),
        (
            {"name": "客户记录清洗", "requirement": "批量清洗 JSON 记录，检查必填字段并返回有效列表"},
            [
                "供运营同事导入客户资料前筛掉不完整记录。",
                "输入 JSON 记录数组和必填字段数组，例如 name、email。",
                "输出清洗后的有效记录、有效数量和每行缺失字段。",
                "字符串字段要去掉首尾空白；必填字段为空就判为缺失；记录不是对象或输入不是数组时要返回明确错误，不自动补数据。",
                "Alice 前后空格会被清理；空 name 的记录必须出现在 missing_rows。",
            ],
            {"records": [{"name": " Alice ", "email": "a@example.com"}, {"name": "", "email": ""}], "required_fields": ["name"]},
            {"items": [{"name": "Alice", "email": "a@example.com"}], "count": 1, "missing_rows": [{"index": 1, "missing": ["name"]}]},
        ),
        (
            {"name": "文本检查器", "requirement": "清理用户输入文本的空白，并输出行数、字符数和预览"},
            [
                "供内容运营在提交文案前快速检查文本是否干净。",
                "输入一段多行文本，可能有空行和每行两端的空白。",
                "输出清理后的文本、有效行数、字符数和完整预览。",
                "去掉每行首尾空格并丢弃空白行，但保留剩余行之间的换行；空文本要返回零行和空预览，输入不是文本时给出错误。",
                "两行带空白的输入清理后应保留两行，字符数为 7。",
            ],
            {"text": " 第一行 " + "\n\n" + " 第二行 "},
            {"text": "第一行\n第二行", "line_count": 2, "character_count": 7, "preview": "第一行\n第二行"},
        ),
    ],
)
def test_code_first_projects_run_in_fixed_html_then_compile_workflow(client, test_account, payload, answers, inputs, expected):
    created = client.post("/agentos/code-projects", json=payload)
    assert created.status_code == 200
    project = created.json["data"]
    assert project["status"] == "clarifying"
    assert project["clarification"]["current_index"] == 0
    assert project["conversation"][-1]["type"] == "clarification_question"
    asset_before_code = client.get(f"/agentos/solution-assets/{project['asset_id']}")
    assert asset_before_code.status_code == 200
    assert asset_before_code.json["data"]["version"]["snapshot"]["stage"] == "clarification_started"

    project = _finish_clarification(client, project["project_id"], answers)
    assert project["status"] == "html_ready"
    assert project["quality_gate"]["passed"] is True
    assert project["system_validation"]["passed"] is True
    assert project["system_validation"]["input"] == project["contract"]["example_input"]
    assert project["system_validation"]["output"]
    assert {"app.py", "tests/test_app.py", "AGENTS.md"}.issubset(project["files"])
    assert project["asset_id"]
    asset_before_demo = client.get(f"/agentos/solution-assets/{project['asset_id']}")
    assert asset_before_demo.status_code == 200
    assert asset_before_demo.json["data"]["source_type"] == "code_first"
    assert asset_before_demo.json["data"]["version"]["snapshot"]["files"]["app.py"]

    match = re.search(r"token=([^&]+)$", project["demo_url"])
    assert match
    token = match.group(1)
    demo = client.get(f"{project['demo_url']}&api_prefix=/api")
    assert demo.status_code == 200
    assert b'"/api/agentos/code-projects/' in demo.data

    executed = client.post(
        f"/agentos/code-projects/{project['project_id']}/demo/execute?token={token}",
        json={"inputs": inputs},
    )
    assert executed.status_code == 200
    run = executed.json["data"]
    assert run["status"] == "succeeded"
    assert run["output"] == expected
    project_after_run = client.get(f"/agentos/code-projects/{project['project_id']}")
    assert [message["type"] for message in project_after_run.json["data"]["conversation"]][-2:] == ["demo_input", "demo_output"]

    versions_after_demo = client.get(f"/agentos/solution-assets/{project['asset_id']}/versions")
    assert versions_after_demo.status_code == 200
    assert len(versions_after_demo.json["data"]) == 3
    assert versions_after_demo.json["data"][0]["snapshot"]["html_demo_run"]["output"] == expected
    assert versions_after_demo.json["data"][0]["snapshot"]["conversation"][-1]["type"] == "demo_output"

    confirmed = client.post(f"/agentos/code-projects/{project['project_id']}/confirm", json={})
    assert confirmed.status_code == 200
    assert confirmed.json["data"]["workflow_id"]
    assert confirmed.json["data"]["asset_id"] == project["asset_id"]
    versions_after_confirm = client.get(f"/agentos/solution-assets/{project['asset_id']}/versions")
    assert len(versions_after_confirm.json["data"]) == 4
    assert versions_after_confirm.json["data"][0]["snapshot"]["stage"] == "workflow_compiled"
    graph = confirmed.json["data"]["draft_graph"]
    assert len(graph["nodes"]) == 3
    start_node = next(node for node in graph["nodes"] if node["node_type"] == "start")
    code_node = next(node for node in graph["nodes"] if node["node_type"] == "code")
    assert [item["name"] for item in start_node["inputs"]] == list(inputs)
    assert [item["name"] for item in code_node["inputs"]] == list(inputs)
    assert all(item["name"] != "input" for item in start_node["inputs"])
    assert all(item["meta"]["label"] for item in start_node["inputs"])
    workflow = WorkflowTool(
        workflow_config=WorkflowConfig(
            account_id=test_account.id,
            name="code_first_test",
            description="验证 Code-first 编译后的工作流可以执行",
            nodes=graph["nodes"],
            edges=graph["edges"],
        )
    )
    chunks = list(workflow.stream(inputs))
    final_state = next(reversed(chunks)).values().__iter__().__next__()
    assert final_state["outputs"]["result"] == expected


def test_html_feedback_keeps_timeline_and_returns_to_demo(client):
    created = client.post("/agentos/code-projects", json={"requirement": "检查并清理用户提交的文本"})
    project = _finish_clarification(
        client,
        created.json["data"]["project_id"],
        [
            "供编辑在发布前检查文本。",
            "输入一段带换行的文本。",
            "输出清理后的文本和统计结果。",
            "去掉空白行并保留有效内容；空文本要有清楚结果。",
            "字符数和预览必须正确。",
        ],
    )
    match = re.search(r"token=([^&]+)$", project["demo_url"])
    assert match
    token = match.group(1)
    feedback = client.post(
        f"/agentos/code-projects/{project['project_id']}/demo/feedback?token={token}",
        json={"feedback": "输出要继续保留字符数和预览字段。"},
    )
    assert feedback.status_code == 200
    assert feedback.json["data"]["status"] == "html_ready"
    assert feedback.json["data"]["system_validation"]["passed"] is True
    assert [event["type"] for event in feedback.json["data"]["timeline"]][-2:] == ["user_feedback", "code_repair_not_applied"]
    conversation = feedback.json["data"]["conversation"]
    assert [item["type"] for item in conversation][-2:] == ["feedback", "code_repair_not_applied"]
    assert conversation[-2]["data"]["feedback"] == "输出要继续保留字符数和预览字段。"
    assert conversation[-2]["data"]["test_evidence"]["status"] == "not_run"
    assert feedback.json["data"]["last_repair"]["status"] == "no_change"
    versions = client.get(f"/agentos/solution-assets/{project['asset_id']}/versions")
    assert versions.status_code == 200
    assert versions.json["data"][0]["snapshot"]["stage"] == "code_and_tests_ready"


def test_system_acceptance_rejects_a_function_only_program(tmp_path):
    contract = build_contract({"name": "文本检查器", "requirement": "清理文本并输出行数"})
    materialize_project(tmp_path, contract)
    (tmp_path / "app.py").write_text("def main(params):\n    return {'ok': True}\n", encoding="utf-8")

    validation = run_system_acceptance(tmp_path, contract.as_dict())

    assert validation["passed"] is False
    assert "__main__ 入口" in validation["error"]


def test_system_acceptance_rejects_base64_word_output(tmp_path):
    contract = build_contract({"name": "MD 转 Word", "requirement": "把 Markdown 转成可下载 Word 文件"})
    materialize_project(tmp_path, contract)
    (tmp_path / "app.py").write_text(
        "import json\nimport sys\n\ndef main(params):\n    return {'content_base64': 'old-value', 'filename': 'output.docx', 'mime_type': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document', 'paragraph_count': 1}\n\nif __name__ == '__main__':\n    print(json.dumps(main(json.load(sys.stdin))))\n",
        encoding="utf-8",
    )
    (tmp_path / "tests" / "test_app.py").write_text(
        "import unittest\nfrom app import main\n\nclass AppTests(unittest.TestCase):\n    def test_legacy_shape(self):\n        self.assertIn('content_base64', main({'text': 'hello'}))\n",
        encoding="utf-8",
    )

    validation = run_system_acceptance(tmp_path, contract.as_dict())

    assert validation["passed"] is False
    assert "Base64" in validation["error"]
    assert validation["output_validation"]["passed"] is False


def test_markdown_to_word_demo_and_compiled_workflow_return_file_urls(client, test_account):
    created = client.post("/agentos/code-projects", json={
        "name": "MD 转 Word URL 输出", "requirement": "把 Markdown 转成可下载的 Word 文件，结果必须是 URL，禁止 Base64。",
    })
    project = _finish_clarification(
        client,
        created.json["data"]["project_id"],
        [
            "供内容运营把 Markdown 文档导出为 Word。",
            "输入一段 Markdown 文本。",
            "输出一个可下载的 Word 文件 URL、文件名和段落数。",
            "保留标题和无序列表；空文本要明确报错；绝对不能返回 Base64。",
            "用标题、一个普通段落和两个列表项生成可下载的 converted.docx。",
        ],
    )
    assert project["system_validation"]["passed"] is True
    assert "content_base64" not in project["system_validation"]["output"]
    assert project["system_validation"]["output"]["file_path"].endswith("converted.docx")

    token_match = re.search(r"token=([^&]+)$", project["demo_url"])
    assert token_match
    token = token_match.group(1)
    executed = client.post(
        f"/agentos/code-projects/{project['project_id']}/demo/execute?token={token}",
        json={"inputs": {"text": "# 标题\n\n正文\n\n- 第一项\n- 第二项"}},
    )
    assert executed.status_code == 200
    demo_output = executed.json["data"]["output"]
    assert demo_output["file_url"].startswith("/artifacts/")
    assert "file_path" not in demo_output
    assert "content_base64" not in demo_output
    downloaded = client.get(demo_output["file_url"])
    assert downloaded.status_code == 200
    assert downloaded.data.startswith(b"PK")

    confirmed = client.post(f"/agentos/code-projects/{project['project_id']}/confirm", json={})
    assert confirmed.status_code == 200
    workflow = WorkflowTool(workflow_config=WorkflowConfig(
        account_id=test_account.id,
        name="markdown_to_word_url",
        description="验证编译后的工作流只返回文件 URL",
        nodes=confirmed.json["data"]["draft_graph"]["nodes"],
        edges=confirmed.json["data"]["draft_graph"]["edges"],
    ))
    chunks = list(workflow.stream({"text": "# 工作流标题\n\n正文"}))
    final_state = next(reversed(chunks)).values().__iter__().__next__()
    workflow_output = final_state["outputs"]["result"]
    assert workflow_output["file_url"].startswith("/artifacts/")
    assert "file_path" not in workflow_output
    assert "content_base64" not in workflow_output


def test_workflow_compiler_preserves_nested_helper_return_values():
    source = '''
import json
import sys

def main(params):
    def split_value(value):
        return value, value + 1

    left, right = split_value(int(params.get("value", 0)))
    return {"sum": left + right}

if __name__ == "__main__":
    print(json.dumps(main(json.load(sys.stdin))))
'''

    compiled = workflow_code_from_project(source)
    namespace: dict[str, object] = {}
    exec(compiled, namespace)
    main = cast(Callable[[dict[str, int]], dict[str, dict[str, int]]], namespace["main"])

    assert main({"value": 3}) == {"output": {"sum": 7}}


def test_ambiguous_requirement_is_completed_through_contextual_conversation(client):
    created = client.post(
        "/agentos/code-projects",
        json={"name": "模糊客户表处理", "requirement": "我想帮运营同事把每天导出的客户表整理一下"},
    )
    assert created.status_code == 200
    project = created.json["data"]
    first_question = project["conversation"][-1]
    assert project["status"] == "clarifying"
    assert first_question["type"] == "clarification_question"
    assert "【使用场景｜第 1/5 轮】" in first_question["content"]
    assert "我目前理解" in first_question["content"]
    assert "为什么继续问" in first_question["content"]
    assert "自由回答" in first_question["content"]

    first_answer = "运营同事要在导入 CRM 前，找出资料不完整的客户记录。"
    progressed = client.post(f"/agentos/code-projects/{project['project_id']}/messages", json={"message": first_answer})
    assert progressed.status_code == 200
    second_question = progressed.json["data"]["conversation"][-1]
    assert "【输入与示例｜第 2/5 轮】" in second_question["content"]
    assert "已确认 goal：运营同事要在导入 CRM 前" in second_question["content"]

    completed = _finish_clarification(
        client,
        project["project_id"],
        [
            "输入 CSV 导出的客户记录数组，name 和 email 是必填字段。",
            "输出有效记录、有效数量，以及每条无效记录缺失的字段。",
            "去掉字符串首尾空格；必填字段为空就判无效；输入不是记录数组时返回错误。",
            "Alice 前后空格应被清理，空 name 的记录要出现在 missing_rows。",
        ],
    )
    assert completed["status"] == "html_ready"
    assert completed["clarification"]["current_index"] == 5
    assert len(completed["clarification"]["answers"]) == 5
    assert "运营同事要在导入 CRM 前" in completed["conversation"][2]["content"]
