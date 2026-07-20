from pathlib import Path

from internal.core.tools.builtin_tools.providers.ai_quant.ai_quant import (
    build_quant_report_payload,
    validate_financials_payload,
)


def _financials():
    return {
        "company": "示例公司",
        "period": "2025",
        "balance_sheet": {"total_assets": 1000, "total_liabilities": 400, "total_equity": 600},
    }


def test_financials_gate_requires_identity_and_evidence():
    ok = validate_financials_payload(
        _financials(),
        [{"title": "现金流观察", "evidence": [{"statement": "cash_flow", "account": "经营活动现金流", "period": "2025", "value": 20}]}],
    )
    assert ok["ok"] is True
    assert ok["identity"]["ok"] is True
    blocked = validate_financials_payload(_financials(), [{"title": "无证据"}])
    assert blocked["ok"] is False
    assert "finding_evidence_failed" in blocked["failure_reasons"]


def test_report_build_is_blocked_on_failed_gate(tmp_path: Path):
    blocked = build_quant_report_payload(financials={"balance_sheet": {}}, findings=[])
    assert blocked["status"] == "blocked"
    passed = build_quant_report_payload(
        financials=_financials(),
        findings=[{"title": "现金流", "text": "正常", "evidence": [{"statement": "cash_flow", "account": "经营活动现金流", "period": "2025", "value": 20}]}],
        output_dir=str(tmp_path),
    )
    assert passed["status"] == "succeeded"
    assert (tmp_path / "quant-report.html").exists()
