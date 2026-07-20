from pathlib import Path

from internal.core.agentic_projects.case19_20 import (
    CASE_SPECS,
    compare_workflow_structure,
    direct_workflow_graph,
    run_case_local_fixture,
    spec_to_graph_control_graph,
)


def test_case19_dual_route_keeps_scan_read_only_and_exposes_missing_safety_gate(tmp_path: Path):
    evidence = run_case_local_fixture("github_secret_auditor", tmp_path)
    comparison = compare_workflow_structure("github_secret_auditor")

    assert evidence["automatic_precheck"] == "passed"
    assert evidence["hard_assertions"]["read_only"] is True
    assert evidence["hard_assertions"]["allow_push_false"] is True
    assert evidence["hard_assertions"]["findings_redacted"] is True
    assert comparison["verdict"] == "not_qualified"
    assert {"scope_guard", "human_gate"} <= set(comparison["missing_required_nodes"])
    assert "scope_guard" in {node["id"] for node in direct_workflow_graph(CASE_SPECS["github_secret_auditor"])["nodes"]}


def test_case20_dual_route_retains_state_transitions_and_missing_governance_nodes(tmp_path: Path):
    evidence = run_case_local_fixture("security_guardian", tmp_path)
    comparison = compare_workflow_structure("security_guardian")

    assert evidence["automatic_precheck"] == "passed"
    assert evidence["hard_assertions"]["state_verified"] is True
    assert evidence["hard_assertions"]["verification_artifact"] is True
    assert comparison["verdict"] == "not_qualified"
    assert {"scope_guard", "remediation_gate", "verification"} <= set(comparison["missing_required_nodes"])
    generated = spec_to_graph_control_graph(CASE_SPECS["security_guardian"])
    assert generated["generation_source"] == "spec_to_graph_model_free_control"


def test_all_case_assets_have_same_sop_input_and_actionable_todos():
    for case_key, spec in CASE_SPECS.items():
        assert spec["sop_asset_name"]
        assert spec["sample_input"]
        assert spec["todo"]
        for item in spec["todo"]:
            assert item["title"].startswith("[TODO]")
            assert all(item[field] for field in ("reason", "impact", "fallback", "acceptance"))
        assert direct_workflow_graph(spec)["case_sop_asset"] == spec["sop_asset_name"]
