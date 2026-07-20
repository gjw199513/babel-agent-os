#!/usr/bin/env python
# -*- coding: utf-8 -*-
from uuid import uuid4

from internal.model import Workflow
from pkg.response import HttpCode


def test_data_asset_append_list_manage_api(db, test_account, client):
    table_name = f"pytest_asset_{uuid4().hex[:8]}"
    payload = {
        "table_name": table_name,
        "schema": [
            {"name": "title", "type": "string", "nullable": False},
            {"name": "score", "type": "integer", "nullable": True},
            {"name": "amount", "type": "decimal", "nullable": True},
        ],
        "rows": [{"title": "hello", "score": 3, "amount": 12.5}],
    }
    appended = client.post("/data-assets/append", json=payload)
    assert appended.status_code == 200
    assert appended.json["code"] == HttpCode.SUCCESS
    asset_id = appended.json["data"]["asset"]["id"]

    listed = client.get("/data-assets")
    assert listed.json["code"] == HttpCode.SUCCESS
    assert any(item["id"] == asset_id for item in listed.json["data"])

    rows = client.get(f"/data-assets/{asset_id}/rows")
    assert rows.json["data"]["rows"][0]["title"] == "hello"
    assert rows.json["data"]["rows"][0]["amount"] == "12.500000"
    row = rows.json["data"]["rows"][0]

    updated = client.patch(f"/data-assets/{asset_id}/rows/{row['_id']}", json={
        "data": {"score": 4}, "version": row["_version"],
    })
    assert updated.json["code"] == HttpCode.SUCCESS
    assert updated.json["data"]["score"] == 4

    field = client.post(f"/data-assets/{asset_id}/schema/fields", json={
        "name": "stance", "type": "text", "nullable": True,
    })
    assert field.json["code"] == HttpCode.SUCCESS
    assert field.json["data"]["name"] == "stance"

    refreshed = client.get(f"/data-assets/{asset_id}/rows")
    assert "stance" in refreshed.json["data"]["rows"][0]

    deleted = client.delete(f"/data-assets/{asset_id}/rows/{row['_id']}", json={
        "version": updated.json["data"]["_version"],
    })
    assert deleted.json["code"] == HttpCode.SUCCESS


def test_schema_change_invalidates_referencing_workflow(db, test_account, client):
    table_name = f"pytest_ref_{uuid4().hex[:8]}"
    appended = client.post("/data-assets/append", json={
        "table_name": table_name,
        "schema": [{"name": "title", "type": "text", "nullable": True}],
        "rows": [{"title": "before"}],
    })
    asset_id = appended.json["data"]["asset"]["id"]
    workflow = Workflow(
        account_id=test_account.id,
        name="referencing workflow",
        tool_call_name=f"ref_{uuid4().hex[:8]}",
        graph={"nodes": [{"provider_id": "data_asset", "params": {"table_name": table_name, "field": "title"}}]},
        draft_graph={},
        status="published",
        is_debug_passed=True,
    )
    db.session.add(workflow)
    db.session.flush()

    renamed = client.patch(f"/data-assets/{asset_id}/schema/fields/title", json={"name": "headline"})
    assert renamed.json["code"] == HttpCode.SUCCESS
    assert renamed.json["data"]["affected_workflows"][0]["id"] == str(workflow.id)
    db.session.refresh(workflow)
    assert workflow.status == "draft"
    assert workflow.is_debug_passed is False
