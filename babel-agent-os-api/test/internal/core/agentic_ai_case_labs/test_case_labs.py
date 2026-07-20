from pathlib import Path

from internal.core.agentic_ai_case_labs.case_labs import CASE_SPECS, CaseLabRunner, compare_pair, _graph


def test_every_case_has_common_sop_and_two_distinguishable_workflows():
    assert {spec["key"] for spec in CASE_SPECS} == {"lesson15_crm", "lesson16_17_refactor", "lesson18_ai_quant"}
    for spec in CASE_SPECS:
        direct = _graph(spec, "Agent设计版")
        generated = _graph(spec, "SpecToGraph生成版")
        assert direct["contract"]["sop_data_asset"] is True
        assert generated["generation"]["source"] == "spec_to_graph"
        assert generated["generation"]["status"] == "provisional_todo"
        assert len(direct["nodes"]) == len(spec["stages"]) + 2


def test_comparison_keeps_generation_gap_visible():
    spec = CASE_SPECS[0]
    run = {"status": "succeeded", "hard_check_results": {}, "command_result": {"returncode": 0}}
    comparison = compare_pair(spec, {"Agent设计版": {**run, "generation_status": "complete"}, "SpecToGraph生成版": {**run, "generation_status": "provisional_todo"}})
    assert comparison["automatic_verdict"] == "partial_todo"
    assert comparison["same_input"] is True
    assert "正式生成" in comparison["difference"]


def test_refactor_runner_never_uses_user_worktree(tmp_path: Path):
    spec = next(item for item in CASE_SPECS if item["key"] == "lesson16_17_refactor")
    result = CaseLabRunner(tmp_path).run_refactor(spec, tmp_path / "run")
    assert result["hard_check_results"]["isolated_fixture"] is True
    assert result["hard_check_results"]["no_commit_or_push"] is True
