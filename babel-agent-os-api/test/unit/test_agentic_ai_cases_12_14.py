from __future__ import annotations

from pathlib import Path
from typing import Any, cast

from internal.core.agentic_ai_business.cases_12_14 import (
    CASE_SPECS,
    build_agent_designed_graph,
    build_spec_to_graph_snapshot,
    compare_workflow_routes,
    default_sample_inputs,
    register_cases_12_14,
    run_local_baseline,
)
from internal.model import Skill, SkillVersion, WorkbenchProject, WorkbenchProjectAsset
from internal.service.skill_service import SkillService


def _inputs() -> dict[str, dict]:
    return default_sample_inputs()


def test_agent_baselines_cover_hard_business_rules() -> None:
    for case_key, payload in _inputs().items():
        result = run_local_baseline(case_key, payload)
        assert result["status"] == "succeeded"
        assert result["external_execution"] == "disabled"
        assert all(item["passed"] for item in result["assertions"])


def test_spec_to_graph_snapshots_use_current_compiler_and_report_gap() -> None:
    for case in CASE_SPECS:
        generated = build_spec_to_graph_snapshot(case.key)
        assert generated["generation_evidence"]["generator"] == "SpecToGraphService._compile_preview_candidate"
        assert generated["generation_evidence"]["live_model_called"] is False
        assert generated["draft_graph"]["nodes"]
        direct = build_agent_designed_graph(case.key)
        assert any(node["id"] == "load_sop" for node in direct["nodes"])
        comparison = compare_workflow_routes(case.key, _inputs()[case.key])
        assert comparison["comparison"]["errors"]
        assert comparison["comparison"]["human_review_checklist"]


def test_registers_each_case_as_workbench_project_with_preserved_evidence(db, test_account) -> None:
    packages = register_cases_12_14(test_account, _inputs())
    assert len(packages) == 3
    for package in packages:
        project = db.session.get(WorkbenchProject, package["project_id"])
        assert project is not None
        assert project.name.startswith("[部分 TODO]")
        refs = db.session.query(WorkbenchProjectAsset).filter(WorkbenchProjectAsset.project_id == project.id).all()
        assert {item.asset_type for item in refs} >= {"workflow", "data_asset", "skill", "solution_asset"}
        assert any(item.role == "comparison_test_evidence" for item in refs)
        skill_ref = next(item for item in refs if item.asset_type == "skill")
        skill = cast(Any, db.session.get(Skill, skill_ref.asset_id))
        assert skill is not None
        detail = cast(Any, SkillService(db).get_detail(skill.id, test_account))
        assert detail.working_tree_status == "synced"
        assert [item["path"] for item in detail.current_files] == ["SKILL.md"]
        assert db.session.query(SkillVersion).filter(SkillVersion.skill_id == skill.id).count() == 1

    # Repeat registration must only replace project references, not create a
    # second project or delete the retained comparison evidence.
    repeated = register_cases_12_14(test_account, _inputs())
    assert {item["project_id"] for item in packages} == {item["project_id"] for item in repeated}


def test_reference_sample_files_are_available_for_manual_review() -> None:
    root = Path(__file__).resolve().parents[3] / "babel-agent-os-website-research" / "agentic-ai"
    assert (root / "xhs-auto-publisher/examples/assets/Openclaw商业应用场景.jpg").is_file()
    assert (root / "financial-automation/runtime/sample_run_input/hotel_invoice.pdf").is_file()
    assert (root / "morning-newspaper/references/editorial_rules.md").is_file()
