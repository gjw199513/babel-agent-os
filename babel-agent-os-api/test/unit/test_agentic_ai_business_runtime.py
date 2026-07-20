from internal.core.agentic_ai_business.runtime import build_run_receipt, validate_manifest


def _manifest() -> dict:
    roles = ["workflow", "skill", "agent", "worker", "config_schema", "manifest"]
    return {
        "manifest_version": "1.0",
        "project_key": "crm_assistant",
        "plan_path": "babel-agent-os-website-research/agentic-ai/Babel-AgentOS复刻第12-20节项目可行性方案.md",
        "plan_section": 15,
        "source_dir": "babel-agent-os-website-research/agentic-ai/CRM-Assistant",
        "scope": "backend_api_only",
        "browser_tests": False,
        "assets": [{"asset_type": role, "asset_id": f"{role}-id", "role": role} for role in roles],
        "acceptance_rules": ["readback is required"],
    }


def test_manifest_requires_all_packaging_roles() -> None:
    result = validate_manifest(_manifest())
    assert result["valid"] is True
    assert result["asset_count"] == 6

    broken = _manifest()
    broken["assets"] = [item for item in broken["assets"] if item["role"] != "config_schema"]
    assert validate_manifest(broken)["valid"] is False


def test_write_plan_without_readback_is_not_completed() -> None:
    receipt = build_run_receipt(
        "financial_automation",
        status="succeeded",
        artifacts=["bitable_write_plan.json"],
        readback={"required": True, "ok": False},
    )
    assert receipt["status"] == "pending_readback"
    assert receipt["completed"] is False


def test_local_artifact_receipt_can_complete_without_external_readback() -> None:
    receipt = build_run_receipt(
        "crm_assistant",
        status="succeeded",
        artifacts=["crm_packet.json"],
        readback={"required": False},
    )
    assert receipt["status"] == "succeeded"
    assert receipt["completed"] is True
