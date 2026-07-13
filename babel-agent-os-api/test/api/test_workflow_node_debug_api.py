#!/usr/bin/env python
# -*- coding: utf-8 -*-
import json
from uuid import uuid4

from internal.entity.workflow_entity import WorkflowStatus
from internal.model import Workflow, WorkflowRunTrace, WorkflowRunTraceEvent
from pkg.response import HttpCode


def test_workflow_node_debug_history_and_pin_api(db, test_account, client):
    node_id = str(uuid4())
    end_node_id = str(uuid4())
    workflow = Workflow(
        account_id=test_account.id,
        name="pytest node debug workflow",
        tool_call_name=f"pytest_node_debug_{uuid4().hex[:8]}",
        icon="https://cdn.imooc.com/icon.png",
        description="pytest node debug workflow",
        graph={},
        draft_graph={
            "nodes": [
                {
                    "id": node_id,
                    "node_type": "start",
                    "title": "开始节点",
                    "description": "测试节点",
                    "inputs": [
                        {
                            "name": "query",
                            "description": "测试输入",
                            "required": True,
                            "type": "string",
                            "value": {"type": "literal", "content": ""},
                        }
                    ],
                    "position": {"x": 0, "y": 0},
                },
                {
                    "id": end_node_id,
                    "node_type": "end",
                    "title": "结束节点",
                    "description": "结束节点",
                    "outputs": [
                        {
                            "name": "result",
                            "description": "测试输出",
                            "required": True,
                            "type": "string",
                            "value": {
                                "type": "ref",
                                "content": {
                                    "ref_node_id": node_id,
                                    "ref_var_name": "query",
                                },
                            },
                        }
                    ],
                    "position": {"x": 280, "y": 0},
                }
            ],
            "edges": [
                {
                    "id": str(uuid4()),
                    "source": node_id,
                    "source_type": "start",
                    "source_handle_id": None,
                    "target": end_node_id,
                    "target_type": "end",
                }
            ],
        },
        status=WorkflowStatus.DRAFT,
    )
    db.session.add(workflow)
    db.session.flush()

    debug_resp = client.post(f"/workflows/{workflow.id}/debug-nodes/{node_id}/run", json={"query": "hello"})
    assert debug_resp.status_code == 200
    assert debug_resp.json["code"] == HttpCode.SUCCESS
    record = debug_resp.json["data"]
    assert record["node_id"] == node_id
    assert record["outputs"] == {"query": "hello"}

    history_resp = client.get(f"/workflows/{workflow.id}/debug-nodes/{node_id}/histories")
    assert history_resp.status_code == 200
    assert history_resp.json["code"] == HttpCode.SUCCESS
    assert history_resp.json["data"][0]["id"] == record["id"]
    assert history_resp.json["data"][0]["outputs"] == {"query": "hello"}

    pin_resp = client.post(f"/workflows/{workflow.id}/debug-nodes/{node_id}/pin", json={
        "debug_record_id": record["id"],
    })
    assert pin_resp.status_code == 200
    assert pin_resp.json["code"] == HttpCode.SUCCESS
    assert pin_resp.json["data"]["is_pinned"] is True

    pins_resp = client.get(f"/workflows/{workflow.id}/debug-nodes/pins")
    assert pins_resp.status_code == 200
    assert pins_resp.json["code"] == HttpCode.SUCCESS
    assert pins_resp.json["data"][0]["id"] == record["id"]

    unpin_resp = client.post(f"/workflows/{workflow.id}/debug-nodes/{node_id}/unpin")
    assert unpin_resp.status_code == 200
    assert unpin_resp.json["code"] == HttpCode.SUCCESS

    pins_after_unpin_resp = client.get(f"/workflows/{workflow.id}/debug-nodes/pins")
    assert pins_after_unpin_resp.status_code == 200
    assert pins_after_unpin_resp.json["data"] == []


def test_workflow_human_decision_waits_and_resumes_debug_run(db, test_account, client):
    start_id, human_id, code_id, end_id = [str(uuid4()) for _ in range(4)]

    def ref_variable(name, ref_node_id, ref_var_name, variable_type="object"):
        return {
            "name": name,
            "description": "",
            "required": True,
            "type": variable_type,
            "value": {"type": "ref", "content": {
                "ref_node_id": ref_node_id,
                "ref_var_name": ref_var_name,
            }},
        }

    workflow = Workflow(
        account_id=test_account.id,
        name="pytest human decision workflow",
        tool_call_name=f"pytest_human_decision_{uuid4().hex[:8]}",
        icon="https://cdn.imooc.com/icon.png",
        description="pytest human decision workflow",
        graph={},
        draft_graph={
            "nodes": [
                {"id": start_id, "node_type": "start", "title": "输入", "inputs": [
                    {"name": "document", "description": "", "required": True, "type": "string", "value": {"type": "generated", "content": None}},
                ]},
                {"id": human_id, "node_type": "human_in_loop", "title": "确认发送", "prompt": "是否发送文件？", "action_summary": "发送文件", "inputs": [
                    ref_variable("document", start_id, "document", "string"),
                ]},
                {"id": code_id, "node_type": "code", "title": "执行发送", "code": "def main(params):\n    return {'output': {'sent': True}}\n", "inputs": [
                    ref_variable("input", human_id, "payload"),
                ], "outputs": [
                    {"name": "output", "description": "", "required": True, "type": "object", "value": {"type": "generated", "content": None}},
                ]},
                {"id": end_id, "node_type": "end", "title": "结束", "outputs": []},
            ],
            "edges": [
                {"id": str(uuid4()), "source": start_id, "source_type": "start", "source_handle_id": None, "target": human_id, "target_type": "human_in_loop"},
                {"id": str(uuid4()), "source": human_id, "source_type": "human_in_loop", "source_handle_id": None, "target": code_id, "target_type": "code"},
                {"id": str(uuid4()), "source": code_id, "source_type": "code", "source_handle_id": None, "target": end_id, "target_type": "end"},
            ],
        },
        status=WorkflowStatus.DRAFT,
    )
    db.session.add(workflow)
    db.session.flush()

    waiting = client.post(f"/workflows/{workflow.id}/debug", json={"document": "待发送文件"})
    assert waiting.status_code == 200
    waiting_payloads = [
        json.loads(line.removeprefix("data: "))
        for line in waiting.get_data(as_text=True).splitlines()
        if line.startswith("data: ")
    ]
    pending = next(item for item in waiting_payloads if item.get("status") == "waiting")
    trace_id = pending["run_trace_id"]
    assert pending["human_pending"]["action_summary"] == "发送文件"
    trace = db.session.get(WorkflowRunTrace, trace_id)
    assert trace is not None
    assert trace.status == "waiting"

    resumed = client.post(
        f"/workflows/{workflow.id}/run-traces/{trace_id}/human-decision",
        json={"node_id": human_id, "approved": True},
    )
    assert resumed.status_code == 200
    resumed_text = resumed.get_data(as_text=True)
    assert "event: error" not in resumed_text
    assert '"node_type": "code"' in resumed_text
    assert db.session.get(WorkflowRunTrace, trace_id).status == "resumed"


def test_workflow_run_trace_history_and_detail_api(db, test_account, client):
    node_id = str(uuid4())
    end_node_id = str(uuid4())
    workflow = Workflow(
        account_id=test_account.id,
        name="pytest workflow run trace",
        tool_call_name=f"pytest_run_trace_{uuid4().hex[:8]}",
        icon="https://cdn.imooc.com/icon.png",
        description="pytest workflow run trace",
        graph={},
        draft_graph={
            "nodes": [
                {
                    "id": node_id,
                    "node_type": "start",
                    "title": "开始节点",
                    "description": "测试节点",
                    "inputs": [
                        {
                            "name": "query",
                            "description": "测试输入",
                            "required": True,
                            "type": "string",
                            "value": {"type": "literal", "content": ""},
                        }
                    ],
                    "position": {"x": 0, "y": 0},
                },
                {
                    "id": end_node_id,
                    "node_type": "end",
                    "title": "结束节点",
                    "description": "结束节点",
                    "outputs": [
                        {
                            "name": "result",
                            "description": "测试输出",
                            "required": True,
                            "type": "string",
                            "value": {
                                "type": "ref",
                                "content": {
                                    "ref_node_id": node_id,
                                    "ref_var_name": "query",
                                },
                            },
                        }
                    ],
                    "position": {"x": 280, "y": 0},
                }
            ],
            "edges": [
                {
                    "id": str(uuid4()),
                    "source": node_id,
                    "source_type": "start",
                    "source_handle_id": None,
                    "target": end_node_id,
                    "target_type": "end",
                }
            ],
        },
        status=WorkflowStatus.DRAFT,
    )
    db.session.add(workflow)
    db.session.flush()

    debug_resp = client.post(f"/workflows/{workflow.id}/debug-nodes/{node_id}/run", json={"query": "trace"})
    assert debug_resp.status_code == 200
    assert debug_resp.json["code"] == HttpCode.SUCCESS

    trace = db.session.query(WorkflowRunTrace).filter(
        WorkflowRunTrace.workflow_id == workflow.id,
    ).one()
    assert trace.collector == "agentseek"
    assert trace.source == "workflow_debug"
    assert trace.status == "succeeded"
    assert trace.node_count == 1
    event = db.session.query(WorkflowRunTraceEvent).filter(
        WorkflowRunTraceEvent.trace_id == trace.id,
    ).one()
    assert event.node_id == node_id
    assert event.summary

    history_resp = client.get(f"/workflows/{workflow.id}/run-traces")
    assert history_resp.status_code == 200
    assert history_resp.json["code"] == HttpCode.SUCCESS
    assert history_resp.json["data"][0]["id"] == str(trace.id)
    assert history_resp.json["data"][0]["collector"] == "agentseek"

    detail_resp = client.get(f"/workflows/{workflow.id}/run-traces/{trace.id}")
    assert detail_resp.status_code == 200
    assert detail_resp.json["code"] == HttpCode.SUCCESS
    assert detail_resp.json["data"]["id"] == str(trace.id)
    assert detail_resp.json["data"]["nodes"][0]["node_id"] == node_id
    assert detail_resp.json["data"]["nodes"][0]["payload"]["outputs"] == {"query": "trace"}
