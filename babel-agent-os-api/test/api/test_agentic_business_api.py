"""Backend/API acceptance for plan sections 13-15 (no browser/frontend)."""

from pathlib import Path


PLAN_ROOT = Path(__file__).resolve().parents[3] / "babel-agent-os-website-research" / "agentic-ai"


def test_business_project_run_contracts_are_callable(anonymous_client):
    crm_doc = PLAN_ROOT / "CRM-Assistant/assets/meeting_docs/中国平安龙虾盒子需求梳理会.docx"
    receipt = PLAN_ROOT / "financial-automation/runtime/sample_run_input/hotel_invoice.pdf"
    cases = [
        ("crm_assistant", {"meeting_doc": str(crm_doc)}),
        ("financial_automation", {"receipts": [str(receipt)]}),
        ("morning_newspaper", {"run_date": "2026-07-17"}),
    ]
    for project_key, payload in cases:
        response = anonymous_client.post(f"/agentic-projects/business/{project_key}/runs", json=payload)
        assert response.status_code == 200
        data = response.json["data"]
        assert data["kind"] == f"{project_key}_backend_run"
        assert data["status"] == "validated"
        assert data["state"]["browser_started"] is False
        assert data["state"]["receipt"]["backend_only"] is True
        assert data["artifacts"]


def test_crm_reference_worker_returns_packet_and_evidence(anonymous_client, tmp_path):
    crm_doc = PLAN_ROOT / "CRM-Assistant/assets/meeting_docs/中国平安龙虾盒子需求梳理会.docx"
    response = anonymous_client.post(
        "/agentic-projects/business/crm_assistant/runs",
        json={"meeting_doc": str(crm_doc), "validate_only": False, "output_dir": str(tmp_path)},
    )
    assert response.status_code == 200
    data = response.json["data"]
    assert data["status"] == "succeeded"
    receipt = data["state"]["receipt"]
    assert receipt["completed"] is True
    assert any(path.endswith("crm_packet.json") for path in receipt["artifacts"])
