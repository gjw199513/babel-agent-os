#!/usr/bin/env python
# -*- coding: utf-8 -*-
from uuid import uuid4

from internal.model import StructuredServiceExecution, Workflow
from pkg.response import HttpCode


ICON_URL = "https://cdn.example.com/icon.png"


def _assert_success(resp):
    assert resp.status_code == 200
    payload = resp.get_json()
    assert payload["code"] == HttpCode.SUCCESS
    return payload["data"]


def _unique(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex[:8]}"


def _passthrough_graph():
    start_id = str(uuid4())
    end_id = str(uuid4())
    return {
        "nodes": [
            {
                "id": start_id,
                "node_type": "start",
                "title": "开始",
                "description": "结构化服务表单输入",
                "position": {"x": 0, "y": 0},
                "inputs": [
                    {
                        "name": "topic",
                        "description": "主题",
                        "required": True,
                        "type": "string",
                        "value": {"type": "literal", "content": ""},
                    },
                    {
                        "name": "audience",
                        "description": "受众",
                        "required": False,
                        "type": "string",
                        "value": {"type": "literal", "content": ""},
                    },
                    {
                        "name": "service_level",
                        "description": "服务等级",
                        "required": True,
                        "type": "string",
                        "value": {"type": "literal", "content": "standard"},
                        "meta": {
                            "ui": {
                                "componentType": "select",
                                "options": ["standard", "pro", "enterprise"],
                            },
                        },
                    },
                    {
                        "name": "customer",
                        "description": "客户信息",
                        "required": True,
                        "type": "object",
                        "value": {"type": "literal", "content": {}},
                        "properties": {
                            "company_name": {
                                "name": "company_name",
                                "description": "公司名称",
                                "required": True,
                                "type": "string",
                                "value": {"type": "literal", "content": ""},
                            },
                            "industry": {
                                "name": "industry",
                                "description": "所属行业",
                                "required": True,
                                "type": "list[string]",
                                "value": {"type": "literal", "content": []},
                                "meta": {
                                    "ui": {
                                        "componentType": "multiselect",
                                        "options": ["咨询", "教育", "金融", "制造", "医疗"],
                                    },
                                },
                            },
                            "contact_email": {
                                "name": "contact_email",
                                "description": "联系邮箱",
                                "required": False,
                                "type": "string",
                                "value": {"type": "literal", "content": ""},
                            },
                        },
                    },
                    {
                        "name": "report_markdown",
                        "description": "Markdown 报告",
                        "required": False,
                        "type": "text",
                        "value": {"type": "literal", "content": ""},
                    },
                    {
                        "name": "image_url",
                        "description": "图片地址",
                        "required": False,
                        "type": "string",
                        "value": {"type": "literal", "content": ""},
                    },
                    {
                        "name": "file_url",
                        "description": "文档地址",
                        "required": False,
                        "type": "string",
                        "value": {"type": "literal", "content": ""},
                    },
                    {
                        "name": "metadata_json",
                        "description": "JSON 摘要",
                        "required": False,
                        "type": "json",
                        "value": {"type": "literal", "content": {}},
                    },
                ],
            },
            {
                "id": end_id,
                "node_type": "end",
                "title": "结束",
                "description": "结构化服务输出",
                "position": {"x": 600, "y": 0},
                "outputs": [
                    {
                        "name": "topic",
                        "description": "主题",
                        "required": True,
                        "type": "string",
                        "value": {
                            "type": "ref",
                            "content": {
                                "ref_node_id": start_id,
                                "ref_var_name": "topic",
                            },
                        },
                    },
                    {
                        "name": "audience",
                        "description": "受众",
                        "required": False,
                        "type": "string",
                        "value": {
                            "type": "ref",
                            "content": {
                                "ref_node_id": start_id,
                                "ref_var_name": "audience",
                            },
                        },
                    },
                    {
                        "name": "service_level",
                        "description": "服务等级",
                        "required": True,
                        "type": "string",
                        "value": {
                            "type": "ref",
                            "content": {
                                "ref_node_id": start_id,
                                "ref_var_name": "service_level",
                            },
                        },
                    },
                    {
                        "name": "customer",
                        "description": "客户信息",
                        "required": True,
                        "type": "object",
                        "value": {
                            "type": "ref",
                            "content": {
                                "ref_node_id": start_id,
                                "ref_var_name": "customer",
                            },
                        },
                    },
                    {
                        "name": "report_markdown",
                        "description": "Markdown 报告",
                        "required": False,
                        "type": "text",
                        "value": {
                            "type": "ref",
                            "content": {
                                "ref_node_id": start_id,
                                "ref_var_name": "report_markdown",
                            },
                        },
                    },
                    {
                        "name": "image_url",
                        "description": "结果图片",
                        "required": False,
                        "type": "string",
                        "value": {
                            "type": "ref",
                            "content": {
                                "ref_node_id": start_id,
                                "ref_var_name": "image_url",
                            },
                        },
                    },
                    {
                        "name": "file_url",
                        "description": "结果文档",
                        "required": False,
                        "type": "string",
                        "value": {
                            "type": "ref",
                            "content": {
                                "ref_node_id": start_id,
                                "ref_var_name": "file_url",
                            },
                        },
                    },
                    {
                        "name": "metadata_json",
                        "description": "JSON 摘要",
                        "required": False,
                        "type": "json",
                        "value": {
                            "type": "ref",
                            "content": {
                                "ref_node_id": start_id,
                                "ref_var_name": "metadata_json",
                            },
                        },
                    },
                ],
            },
        ],
        "edges": [
            {
                "id": str(uuid4()),
                "source": start_id,
                "source_type": "start",
                "source_handle_id": None,
                "target": end_id,
                "target_type": "end",
            },
        ],
    }


def test_structured_service_runs_published_workflow_end_to_end(client, db):
    workflow_resp = client.post("/workflows", json={
        "name": _unique("structured_workflow"),
        "tool_call_name": _unique("structured_workflow"),
        "icon": ICON_URL,
        "description": "把表单输入原样输出，用于结构化服务端到端测试",
    })
    workflow_id = _assert_success(workflow_resp)["id"]

    graph = _passthrough_graph()
    _assert_success(client.post(f"/workflows/{workflow_id}/draft-graph", json=graph))
    workflow = db.session.get(Workflow, workflow_id)
    workflow.is_debug_passed = True
    db.session.flush()
    _assert_success(client.post(f"/workflows/{workflow_id}/publish"))

    create_service = client.post("/structured-services", json={
        "name": _unique("structured_service"),
        "description": "把已发布工作流封装成表单服务",
        "icon": ICON_URL,
        "workflow_id": workflow_id,
        "config": {},
    })
    structured_service_id = _assert_success(create_service)["id"]

    draft_config = {
        "form": {"template": "standard", "theme": "blue", "layout": "single"},
        "inputs": {
            "topic": {
                "componentType": "text",
                "label": "主题",
                "placeholder": "请输入主题",
                "required": True,
            },
            "audience": {
                "componentType": "text",
                "label": "受众",
                "placeholder": "请输入受众",
                "required": False,
            },
            "service_level": {
                "componentType": "select",
                "label": "服务等级",
                "placeholder": "请选择服务等级",
                "required": True,
                "options": ["standard", "pro", "enterprise"],
            },
            "customer.company_name": {
                "componentType": "text",
                "label": "公司名称",
                "placeholder": "请输入公司名称",
                "required": True,
            },
            "customer.industry": {
                "componentType": "multiselect",
                "label": "所属行业",
                "placeholder": "请选择所属行业",
                "required": True,
                "multiple": True,
                "options": ["咨询", "教育", "金融", "制造", "医疗"],
            },
            "customer.contact_email": {
                "componentType": "text",
                "label": "联系邮箱",
                "placeholder": "请输入联系邮箱",
                "required": False,
            },
            "report_markdown": {
                "componentType": "textarea",
                "label": "Markdown 报告",
                "placeholder": "请输入 Markdown 报告",
                "required": False,
            },
            "image_url": {
                "componentType": "text",
                "label": "图片地址",
                "placeholder": "请输入图片 URL",
                "required": False,
            },
            "file_url": {
                "componentType": "text",
                "label": "文档地址",
                "placeholder": "请输入文档 URL",
                "required": False,
            },
            "metadata_json": {
                "componentType": "textarea",
                "label": "JSON 摘要",
                "placeholder": "请输入 JSON 摘要",
                "required": False,
            },
        },
        "outputs": {
            "topic": {
                "componentType": "text",
                "label": "主题",
                "syntax_highlight": False,
                "auto_copy": True,
                "displayFormat": "text",
            },
            "audience": {
                "componentType": "text",
                "label": "受众",
                "syntax_highlight": False,
                "auto_copy": True,
                "displayFormat": "text",
            },
            "service_level": {
                "componentType": "text",
                "label": "服务等级",
                "syntax_highlight": False,
                "auto_copy": True,
                "displayFormat": "text",
            },
            "customer": {
                "componentType": "json",
                "label": "客户信息",
                "syntax_highlight": True,
                "auto_copy": True,
                "displayFormat": "json",
            },
            "report_markdown": {
                "componentType": "markdown",
                "label": "Markdown 报告",
                "syntax_highlight": True,
                "auto_copy": True,
                "displayFormat": "markdown",
            },
            "image_url": {
                "componentType": "image",
                "label": "结果图片",
                "syntax_highlight": False,
                "auto_copy": False,
                "displayFormat": "image",
            },
            "file_url": {
                "componentType": "file",
                "label": "结果文档",
                "syntax_highlight": False,
                "auto_copy": False,
                "displayFormat": "document",
            },
            "metadata_json": {
                "componentType": "json",
                "label": "JSON 摘要",
                "syntax_highlight": True,
                "auto_copy": True,
                "displayFormat": "json",
            },
        },
        "display_config": {
            "name": "结构化服务端到端测试",
            "description": "验证表单输入、工作流执行、输出和统计",
            "settings": {
                "require_login": False,
                "collect_statistics": True,
                "max_execution_time": 300,
            },
        },
    }
    _assert_success(client.post(f"/structured-services/{structured_service_id}/draft-config", json={
        "draft_config": draft_config,
    }))
    _assert_success(client.post(f"/structured-services/{structured_service_id}/publish"))

    detail = _assert_success(client.get(f"/structured-services/{structured_service_id}"))
    assert detail["status"] == "published"
    assert detail["config"]["inputs"]["topic"]["required"] is True

    execution = _assert_success(client.post(f"/structured-services/{structured_service_id}/execute", json={
        "input_data": {
            "topic": "AgentOS 结构化服务",
            "audience": "课程运营",
            "service_level": "pro",
            "customer": {
                "company_name": "巴别塔咨询",
                "industry": ["咨询", "教育"],
                "contact_email": "ops@example.com",
            },
            "report_markdown": "# 结构化服务\n\n- 表单输入\n- 工作流输出",
            "image_url": "https://cdn.example.com/result.png",
            "file_url": "https://cdn.example.com/result.pdf",
            "metadata_json": {
                "score": 92,
                "tags": ["workflow", "structured-service"],
            },
        },
    }))
    assert execution["status"] == "completed"
    assert execution["input_data"] == {
        "topic": "AgentOS 结构化服务",
        "audience": "课程运营",
        "service_level": "pro",
        "customer": {
            "company_name": "巴别塔咨询",
            "industry": ["咨询", "教育"],
            "contact_email": "ops@example.com",
        },
        "report_markdown": "# 结构化服务\n\n- 表单输入\n- 工作流输出",
        "image_url": "https://cdn.example.com/result.png",
        "file_url": "https://cdn.example.com/result.pdf",
        "metadata_json": {
            "score": 92,
            "tags": ["workflow", "structured-service"],
        },
    }
    assert execution["output_data"] == {
        "topic": "AgentOS 结构化服务",
        "audience": "课程运营",
        "service_level": "pro",
        "customer": {
            "company_name": "巴别塔咨询",
            "industry": ["咨询", "教育"],
            "contact_email": "ops@example.com",
        },
        "report_markdown": "# 结构化服务\n\n- 表单输入\n- 工作流输出",
        "image_url": "https://cdn.example.com/result.png",
        "file_url": "https://cdn.example.com/result.pdf",
        "metadata_json": {
            "score": 92,
            "tags": ["workflow", "structured-service"],
        },
    }
    assert execution["execution_time"] >= 0

    record = db.session.get(StructuredServiceExecution, execution["id"])
    assert record is not None
    assert record.status == "completed"
    assert record.output_data == execution["output_data"]

    history = _assert_success(client.get(f"/structured-services/{structured_service_id}/executions", query_string={
        "page": 1,
        "size": 10,
    }))
    assert any(item["id"] == execution["id"] for item in history["list"])

    execution_detail = _assert_success(client.get(
        f"/structured-services/{structured_service_id}/executions/{execution['id']}"
    ))
    assert execution_detail["output_data"] == execution["output_data"]

    statistics = _assert_success(client.get(f"/structured-services/{structured_service_id}/statistics"))
    assert statistics["total_executions"] == 1
    assert statistics["success_rate"] == 100.0
    assert statistics["avg_execution_time"] >= 0
