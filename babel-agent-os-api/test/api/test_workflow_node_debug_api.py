#!/usr/bin/env python
# -*- coding: utf-8 -*-
import json
from datetime import datetime
from uuid import uuid4

from internal.entity.workflow_entity import WorkflowResultStatus, WorkflowStatus
from internal.model import Workflow, WorkflowResult, WorkflowRunTrace, WorkflowRunTraceEvent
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


def test_cancel_workflow_run_marks_result_and_trace_as_cancelled(db, test_account, client):
    workflow = Workflow(
        account_id=test_account.id,
        name="pytest workflow cancellation",
        tool_call_name=f"pytest_cancel_{uuid4().hex[:8]}",
        icon="https://cdn.imooc.com/icon.png",
        description="pytest workflow cancellation",
        graph={},
        draft_graph={"nodes": [], "edges": []},
        status=WorkflowStatus.DRAFT,
    )
    db.session.add(workflow)
    db.session.flush()

    result = WorkflowResult(
        account_id=test_account.id,
        workflow_id=workflow.id,
        graph={},
        state=[],
        latency=0,
        status=WorkflowResultStatus.RUNNING.value,
    )
    db.session.add(result)
    db.session.flush()
    trace = WorkflowRunTrace(
        account_id=test_account.id,
        workflow_id=workflow.id,
        workflow_result_id=result.id,
        status=WorkflowResultStatus.RUNNING.value,
        started_at=datetime.now(),
    )
    db.session.add(trace)
    db.session.commit()

    response = client.post(f"/workflows/{workflow.id}/run-traces/{trace.id}/cancel")
    assert response.status_code == 200
    assert response.json["code"] == HttpCode.SUCCESS
    assert response.json["data"]["status"] == WorkflowResultStatus.CANCELLED.value

    db.session.refresh(result)
    db.session.refresh(trace)
    assert result.status == WorkflowResultStatus.CANCELLED.value
    assert trace.status == WorkflowResultStatus.CANCELLED.value
    assert trace.error == "用户主动中断工作流"
