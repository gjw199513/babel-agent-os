"""Server-side contract tests for the GitHub vertical Workflow catalogue."""

from __future__ import annotations

import json
from pathlib import Path

import yaml
from langchain_core.tools import ToolException

from internal.core.builtin_workflows.builtin_workflow_manager import BuiltinWorkflowManager
from internal.core.tools.builtin_tools.providers import BuiltinProviderManager
from internal.core.tools.builtin_tools.providers.github_verticals.antvis_infographic.infographic_render import InfographicRenderTool
from internal.core.tools.builtin_tools.providers.github_verticals.antvis_mcp_server_chart.tool import AntVChartTool
from internal.core.tools.builtin_tools.providers.github_verticals.axtonliu_smart_illustrator.tool import IllustrationPlanTool
from internal.core.tools.builtin_tools.providers.github_verticals.bubkoo_html_to_image.tool import HtmlToImageTool
from internal.core.tools.builtin_tools.providers.github_verticals.iamgio_quarkdown.tool import QuarkdownTool
from internal.core.tools.builtin_tools.providers.github_verticals.linshenkx_prompt_optimizer.tool import PromptOptimizerTool
from internal.model import Workflow


def _body(response):
    assert response.status_code == 200, response.get_data(as_text=True)
    payload = response.get_json()
    assert payload and payload.get("code") in {0, "success"}, payload
    return payload["data"]


def test_github_provider_and_workflow_catalog_are_complete(app):
    """Every package/tool is discoverable through the normal provider managers."""
    provider_manager = BuiltinProviderManager()
    provider = provider_manager.get_provider("github_verticals")
    assert provider is not None

    tool_names = {entity.name for entity in provider.get_tool_entities()}
    position_entries = yaml.safe_load(
        (Path(__file__).parents[2] / "internal/core/tools/builtin_tools/providers/github_verticals/positions.yaml").read_text(encoding="utf-8")
    )
    expected_names = {str(entry["tool_name"]) for entry in position_entries}
    assert tool_names == expected_names
    assert all(provider.get_tool(name) for name in expected_names)
    assert all(provider.get_tool_entity(name).package_id for name in expected_names)

    workflow_manager = BuiltinWorkflowManager()
    github_workflows = [
        workflow for workflow in workflow_manager.get_builtin_workflows()
        if workflow.category == "github_vertical"
    ]
    assert {workflow.github_tool_id for workflow in github_workflows} == expected_names
    assert all(workflow.source_kind == "github" for workflow in github_workflows)


def test_github_catalog_routes_and_account_scoped_add(client, db, test_account):
    """The catalogue is public-to-authenticated users; added graphs belong to one account."""
    providers = _body(client.get("/builtin-tools"))
    github_provider = next(item for item in providers if item["name"] == "github_verticals")
    assert len(github_provider["tools"]) == 20
    assert {item["package_id"] for item in github_provider["tools"]}

    workflows = _body(client.get("/builtin-workflow"))
    github_workflows = [item for item in workflows if item["category"] == "github_vertical"]
    assert len(github_workflows) == 20
    assert all(item["source_kind"] == "github" for item in github_workflows)

    workflow_id = next(item["id"] for item in github_workflows if item["github_tool_id"] == "markdown_query")
    result = _body(client.post("/builtin-workflows/add-to-space", data={"builtin_workflow_id": workflow_id}))
    created = db.session.query(Workflow).filter(Workflow.id == result["id"]).one()
    assert str(created.account_id) == str(test_account.id)
    graph = created.draft_graph
    if isinstance(graph, str):
        graph = json.loads(graph)
    tool_nodes = [node for node in graph["nodes"] if node.get("node_type") == "tool"]
    assert len(tool_nodes) == 1
    assert tool_nodes[0]["provider_id"] == "github_verticals"
    assert tool_nodes[0]["tool_id"] == "markdown_query"


def test_chart_and_content_generation_line_runs_without_browser(client):
    """Project line B keeps deterministic capabilities in Workflow form."""
    expected = {
        "antv_chart_generate",
        "infographic_render",
        "prompt_optimize",
        "illustration_plan",
        "quarkdown_render",
        "html_to_image",
    }
    workflows = _body(client.get("/builtin-workflow"))
    line = {item["github_tool_id"]: item for item in workflows if item["category"] == "github_vertical"}
    assert expected <= set(line)
    assert all(line[name]["workflow_role"] == "node" for name in expected)
    for name in expected:
        detail = _body(client.get(f"/builtin-tools/github_verticals/tools/{name}"))
        assert detail["package_id"]
        assert detail["package_service_surface"] == "workflow_tool"
        assert detail["source_kind"] == "github"

    outputs = {
        "antv_chart_generate": AntVChartTool().invoke({"data_json": '[{"label":"A","value":2}]', "chart_type": "bar", "width": 720}),
        "infographic_render": InfographicRenderTool().invoke({"syntax": "infographic list-row-simple-horizontal-arrow\ndata\n  lists\n    - label 收集\n      desc 输入"}),
        "prompt_optimize": PromptOptimizerTool().invoke({"prompt": "write a report", "objective": "make it auditable", "constraints": "facts only"}),
        "illustration_plan": IllustrationPlanTool().invoke({"markdown": "# Overview\n## Architecture", "visual_style": "editorial"}),
        "quarkdown_render": QuarkdownTool().invoke({"markdown": "# Card\n\n- one"}),
    }
    assert outputs["antv_chart_generate"].startswith("<svg ")
    assert outputs["infographic_render"].startswith("<svg ")
    assert "## Objective" in outputs["prompt_optimize"]
    assert '"plans"' in outputs["illustration_plan"]
    assert "<h1>Card</h1>" in outputs["quarkdown_render"]

    # API-only validation deliberately does not start a browser.  The adapter
    # reports the missing optional runtime explicitly for later retry.
    try:
        HtmlToImageTool().invoke({"html_source": "<h1>Card</h1>", "width": 900, "height": 500})
    except ToolException as exc:
        assert "playwright" in str(exc).lower()
    else:  # pragma: no cover - only reached when a browser runtime is present
        raise AssertionError("html_to_image unexpectedly ran during API-only validation")
