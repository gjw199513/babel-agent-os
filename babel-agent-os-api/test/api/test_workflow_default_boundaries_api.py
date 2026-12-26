from copy import deepcopy
from uuid import uuid4

import pytest

from internal.model import Workflow
from pkg.response import HttpCode


def _create_workflow(client):
    response = client.post(
        "/workflows",
        json={
            "name": f"默认边界工作流 {uuid4().hex[:8]}",
            "tool_call_name": f"default_boundaries_{uuid4().hex[:8]}",
            "icon": "https://cdn.imooc.com/icon.png",
            "description": "验证空工作流的开始和结束边界。",
        },
    )
    assert response.status_code == 200
    return response.json["data"]["id"]


def test_new_workflow_has_connected_start_and_end_boundaries(db, client):
    workflow_id = _create_workflow(client)
    workflow = db.session.get(Workflow, workflow_id)

    assert workflow is not None
    graph = workflow.draft_graph
    assert [node["node_type"] for node in graph["nodes"]] == ["start", "end"]
    assert graph["edges"] == [{
        "id": graph["edges"][0]["id"],
        "source": graph["nodes"][0]["id"],
        "source_type": "start",
        "source_handle_id": None,
        "target": graph["nodes"][1]["id"],
        "target_type": "end",
    }]


def test_get_draft_graph_backfills_a_legacy_empty_workflow(
        db,
        test_account,
        client,
):
    workflow = Workflow(
        account_id=test_account.id,
        name=f"历史空工作流 {uuid4().hex[:8]}",
        tool_call_name=f"legacy_empty_{uuid4().hex[:8]}",
        icon="https://cdn.imooc.com/icon.png",
        description="用于验证历史空草稿补齐。",
        graph={},
        draft_graph={"nodes": [], "edges": []},
        is_debug_passed=True,
        status="draft",
    )
    db.session.add(workflow)
    db.session.commit()

    response = client.get(f"/workflows/{workflow.id}/draft-graph")
    assert response.status_code == 200
    graph = response.json["data"]
    assert [node["node_type"] for node in graph["nodes"]] == ["start", "end"]
    assert len(graph["edges"]) == 1

    db.session.expire_all()
    persisted = db.session.get(Workflow, workflow.id)
    assert persisted is not None
    assert [node["node_type"] for node in persisted.draft_graph["nodes"]] == [
        "start",
        "end",
    ]
    assert persisted.is_debug_passed is False


def test_draft_update_allows_incomplete_graph_without_system_boundary(db, client):
    workflow_id = _create_workflow(client)
    workflow = db.session.get(Workflow, workflow_id)
    assert workflow is not None

    standalone_graph = {
        "nodes": [
            node for node in workflow.draft_graph["nodes"]
            if node["node_type"] == "end"
        ] + [{
            "id": str(uuid4()),
            "node_type": "code",
            "title": "暂未连线的节点",
            "description": "允许先保存，稍后再继续编排。",
            "position": {"x": 280, "y": 120},
        }],
        "edges": [],
    }
    response = client.post(f"/workflows/{workflow_id}/draft-graph", json=standalone_graph)

    assert response.status_code == 200
    assert response.json["code"] == HttpCode.SUCCESS

    db.session.expire_all()
    persisted = db.session.get(Workflow, workflow_id)
    assert persisted is not None
    assert [node["node_type"] for node in persisted.draft_graph["nodes"]] == [
        "end",
        "code",
    ]
    assert persisted.draft_graph["edges"] == []


def test_unbound_tool_draft_is_readable_but_debug_rejects_it(db, client):
    workflow_id = _create_workflow(client)
    workflow = db.session.get(Workflow, workflow_id)
    assert workflow is not None

    incomplete_graph = {
        "nodes": [
            *workflow.draft_graph["nodes"],
            {
                "id": str(uuid4()),
                "node_type": "tool",
                "title": "待绑定工具",
                "description": "工具节点可以先保存，运行前必须绑定具体工具。",
                "position": {"x": 280, "y": 120},
                "tool_type": "provider_tool",
                "provider_id": "",
                "tool_id": "",
                "params": {},
                "inputs": [],
                "outputs": [],
            },
        ],
        "edges": [],
    }
    save_response = client.post(f"/workflows/{workflow_id}/draft-graph", json=incomplete_graph)
    assert save_response.status_code == 200
    assert save_response.json["code"] == HttpCode.SUCCESS

    read_response = client.get(f"/workflows/{workflow_id}/draft-graph")
    assert read_response.status_code == 200
    assert read_response.json["code"] == HttpCode.SUCCESS
    saved_tool = next(
        node for node in read_response.json["data"]["nodes"]
        if node["title"] == "待绑定工具"
    )
    assert saved_tool["provider_id"] == ""
    assert saved_tool["tool_id"] == ""

    debug_response = client.post(f"/workflows/{workflow_id}/debug", json={})
    assert debug_response.status_code == 200
    assert debug_response.json["code"] == HttpCode.VALIDATE_ERROR
    assert "尚未完成工具绑定" in debug_response.json["message"]


def test_disconnected_draft_can_be_saved_but_debug_rejects_it(db, client):
    workflow_id = _create_workflow(client)
    workflow = db.session.get(Workflow, workflow_id)
    assert workflow is not None

    incomplete_graph = {
        "nodes": [
            *workflow.draft_graph["nodes"],
            {
                "id": str(uuid4()),
                "node_type": "code",
                "title": "未接入流程的节点",
                "description": "节点可以先落草稿，运行前必须接入流程。",
                "position": {"x": 280, "y": 120},
            },
        ],
        "edges": [],
    }
    save_response = client.post(f"/workflows/{workflow_id}/draft-graph", json=incomplete_graph)
    assert save_response.status_code == 200
    assert save_response.json["code"] == HttpCode.SUCCESS

    debug_response = client.post(f"/workflows/{workflow_id}/debug", json={})
    assert debug_response.status_code == 200
    assert debug_response.json["code"] == HttpCode.VALIDATE_ERROR
    assert "边列表" in debug_response.json["message"]


def test_draft_update_keeps_container_child_when_transient_canvas_snapshot_loses_parent(db, client):
    workflow_id = _create_workflow(client)
    workflow = db.session.get(Workflow, workflow_id)
    assert workflow is not None
    start_node, end_node = workflow.draft_graph["nodes"]
    container_id = str(uuid4())
    child_id = str(uuid4())
    graph = {
        "nodes": [
            start_node,
            {
                "id": container_id,
                "node_type": "loop_container",
                "title": "批量循环",
                "description": "包含局部子图的循环容器",
                "position": {"x": 260, "y": 0},
            },
            {
                "id": child_id,
                "node_type": "code",
                "title": "循环内处理",
                "description": "必须持续归属循环体",
                "parent_id": container_id,
                "position": {"x": 120, "y": 120},
            },
            end_node,
        ],
        "edges": [
            {
                "id": str(uuid4()),
                "source": start_node["id"],
                "source_type": "start",
                "source_handle_id": None,
                "target": container_id,
                "target_type": "loop_container",
            },
            {
                "id": str(uuid4()),
                "source": container_id,
                "source_type": "loop_container",
                "source_handle_id": None,
                "target": end_node["id"],
                "target_type": "end",
            },
        ],
    }
    first_save = client.post(f"/workflows/{workflow_id}/draft-graph", json=graph)
    assert first_save.status_code == 200
    assert first_save.json["code"] == HttpCode.SUCCESS

    transient_graph = {
        **graph,
        "nodes": [
            {**node, "parent_id": None} if node["id"] == child_id else node
            for node in graph["nodes"]
        ],
    }
    transient_save = client.post(f"/workflows/{workflow_id}/draft-graph", json=transient_graph)
    assert transient_save.status_code == 200
    assert transient_save.json["code"] == HttpCode.SUCCESS

    refreshed = client.get(f"/workflows/{workflow_id}/draft-graph")
    assert refreshed.status_code == 200
    restored_child = next(node for node in refreshed.json["data"]["nodes"] if node["id"] == child_id)
    assert restored_child["parent_id"] == container_id


@pytest.mark.parametrize("container_type", ["loop_container", "iteration_container"])
def test_draft_update_accepts_auto_layout_container_dimensions(db, client, container_type):
    workflow_id = _create_workflow(client)
    workflow = db.session.get(Workflow, workflow_id)
    assert workflow is not None
    start_node, end_node = workflow.draft_graph["nodes"]
    container_id = str(uuid4())
    graph = {
        "nodes": [
            start_node,
            {
                "id": container_id,
                "node_type": container_type,
                "title": "自适应布局容器",
                "description": "容器尺寸来自自适应布局的最终快照",
                "position": {"x": 520, "y": 180},
                "body_position": {"x": 420, "y": 336},
                "canvas_width": 2784,
                "canvas_height": 640,
            },
            end_node,
        ],
        "edges": [],
    }

    saved = client.post(f"/workflows/{workflow_id}/draft-graph", json=graph)
    assert saved.status_code == 200
    assert saved.json["code"] == HttpCode.SUCCESS

    refreshed = client.get(f"/workflows/{workflow_id}/draft-graph")
    assert refreshed.status_code == 200
    restored = next(
        node for node in refreshed.json["data"]["nodes"] if node["id"] == container_id
    )
    assert restored["canvas_width"] == 2784
    assert restored["body_position"] == {"x": 420.0, "y": 336.0}


@pytest.mark.parametrize("container_type", ["loop_container", "iteration_container"])
def test_draft_update_restores_container_omitted_by_transient_canvas_snapshot(
        db,
        client,
        container_type,
):
    workflow_id = _create_workflow(client)
    workflow = db.session.get(Workflow, workflow_id)
    assert workflow is not None
    start_node, end_node = workflow.draft_graph["nodes"]
    container_id = str(uuid4())
    child_id = str(uuid4())
    incoming_edge_id = str(uuid4())
    outgoing_edge_id = str(uuid4())
    graph = {
        "nodes": [
            start_node,
            {
                "id": container_id,
                "node_type": container_type,
                "title": "局部子图容器",
                "description": "验证瞬时快照不能删除父容器",
                "position": {"x": 260, "y": 0},
                "body_position": {"x": 260, "y": 174},
            },
            {
                "id": child_id,
                "node_type": "code",
                "title": "容器内处理",
                "description": "仍然引用父容器",
                "parent_id": container_id,
                "position": {"x": 32, "y": 72},
            },
            end_node,
        ],
        "edges": [
            {
                "id": incoming_edge_id,
                "source": start_node["id"],
                "source_type": "start",
                "source_handle_id": None,
                "target": container_id,
                "target_type": container_type,
            },
            {
                "id": outgoing_edge_id,
                "source": container_id,
                "source_type": container_type,
                "source_handle_id": None,
                "target": end_node["id"],
                "target_type": "end",
            },
        ],
    }
    first_save = client.post(f"/workflows/{workflow_id}/draft-graph", json=graph)
    assert first_save.status_code == 200
    assert first_save.json["code"] == HttpCode.SUCCESS

    transient_graph = {
        "nodes": [
            {**node, "parent_id": None} if node["id"] == child_id else node
            for node in graph["nodes"]
            if node["id"] != container_id
        ],
        "edges": [],
    }
    transient_save = client.post(f"/workflows/{workflow_id}/draft-graph", json=transient_graph)
    assert transient_save.status_code == 200
    assert transient_save.json["code"] == HttpCode.SUCCESS

    refreshed = client.get(f"/workflows/{workflow_id}/draft-graph")
    assert refreshed.status_code == 200
    refreshed_graph = refreshed.json["data"]
    restored_container = next(
        node for node in refreshed_graph["nodes"] if node["id"] == container_id
    )
    restored_child = next(node for node in refreshed_graph["nodes"] if node["id"] == child_id)
    assert restored_container["node_type"] == container_type
    assert restored_container["body_position"] == {"x": 260.0, "y": 174.0}
    assert restored_child["parent_id"] == container_id
    assert {edge["id"] for edge in refreshed_graph["edges"]} == {
        incoming_edge_id,
        outgoing_edge_id,
    }


@pytest.mark.parametrize("container_type", ["loop_container", "iteration_container"])
def test_get_draft_graph_repairs_persisted_orphan_children_from_published_graph(
        db,
        client,
        container_type,
):
    workflow_id = _create_workflow(client)
    workflow = db.session.get(Workflow, workflow_id)
    assert workflow is not None
    start_node, end_node = workflow.draft_graph["nodes"]
    container_id = str(uuid4())
    child_id = str(uuid4())
    graph = {
        "nodes": [
            start_node,
            {
                "id": container_id,
                "node_type": container_type,
                "title": "可恢复容器",
                "description": "从已发布图恢复",
                "position": {"x": 260, "y": 0},
                "body_position": {"x": 260, "y": 174},
            },
            {
                "id": child_id,
                "node_type": "code",
                "title": "遗留子节点",
                "description": "草稿中父容器已丢失",
                "parent_id": container_id,
                "position": {"x": 32, "y": 72},
            },
            end_node,
        ],
        "edges": [
            {
                "id": str(uuid4()),
                "source": start_node["id"],
                "source_type": "start",
                "source_handle_id": None,
                "target": container_id,
                "target_type": container_type,
            },
            {
                "id": str(uuid4()),
                "source": container_id,
                "source_type": container_type,
                "source_handle_id": None,
                "target": end_node["id"],
                "target_type": "end",
            },
        ],
    }
    initial_save = client.post(f"/workflows/{workflow_id}/draft-graph", json=graph)
    assert initial_save.json["code"] == HttpCode.SUCCESS

    db.session.refresh(workflow)
    published_graph = deepcopy(workflow.draft_graph)
    workflow.graph = published_graph
    workflow.draft_graph = {
        "nodes": [node for node in published_graph["nodes"] if node["id"] != container_id],
        "edges": [
            edge for edge in published_graph["edges"]
            if container_id not in {edge["source"], edge["target"]}
        ],
    }
    db.session.commit()

    refreshed = client.get(f"/workflows/{workflow_id}/draft-graph")
    assert refreshed.status_code == 200
    assert refreshed.json["code"] == HttpCode.SUCCESS
    assert any(node["id"] == container_id for node in refreshed.json["data"]["nodes"])

    db.session.expire_all()
    repaired_workflow = db.session.get(Workflow, workflow_id)
    assert repaired_workflow is not None
    assert any(node["id"] == container_id for node in repaired_workflow.draft_graph["nodes"])
