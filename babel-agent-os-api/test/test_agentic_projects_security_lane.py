from pathlib import Path

from internal.core.agentic_projects import JobStore, SecurityGuardianService, SecretAuditorService, XhsPublisherService
from internal.core.agentic_projects.http import bp
from flask import Flask


def test_xhs_job_waits_for_external_worker_and_human_approval(tmp_path: Path):
    image = tmp_path / "cover.png"
    image.write_bytes(b"png")
    service = XhsPublisherService(JobStore())
    job = service.start(account_key="account-1", title="标题", body="正文", images=[str(image)], mode="publish")
    assert job["status"] == "awaiting_login"
    assert job["state"]["worker"] == "external-playwright"
    assert all(not item.get("browser_started") for item in job["artifacts"])
    job = service.resume_after_scan(job["id"], login_confirmed=True)
    assert job["status"] == "preview_pending"
    job = service.approve(job["id"], decision="publish")
    assert job["state"]["approval"] == "publish"


def test_secret_auditor_is_read_only_and_redacts_values(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "config.py").write_text("API_KEY = 'ghp_fixture_value_000000000000'\n", encoding="utf-8")
    service = SecretAuditorService(JobStore())
    job = service.scan(repo)
    report = next(item["payload"] for item in job["artifacts"] if item["name"] == "secret-audit-report.json")
    assert report["read_only"] is True
    assert report["findings"]
    assert "ghp_fixt***0000" in report["findings"][0]["match"]
    assert not (repo / ".git").exists()
    preview = service.repair_preview(job["id"], proposed_changes=[{"path": "config.py", "applied": False}])
    assert preview["status"] == "awaiting_approval"
    approved = service.approve_publish(job["id"], approved=True)
    assert approved["state"]["allow_push"] is True


def test_security_guardian_keeps_recommendation_and_verification_states_distinct(tmp_path: Path):
    config = tmp_path / "settings.json"
    config.write_text('{"api_key": "ghp_fixture_value_000000000000"}', encoding="utf-8")
    service = SecurityGuardianService(JobStore())
    job = service.audit([config], scope="test")
    assert job["state"]["status"] == "detected"
    job = service.generate_recommendations(job["id"])
    assert job["state"]["status"] == "recommendation_generated"
    job = service.confirm_remediation(job["id"], actor="owner")
    assert job["state"]["status"] == "remediation_confirmed"
    job = service.verify(job["id"], passed=True, evidence={"rerun": "clean"})
    assert job["state"]["status"] == "verified"
    evidence = next(item["payload"] for item in job["artifacts"] if item["name"] == "evidence.json")
    assert evidence["risks"][0]["path"] == str(config.resolve())


def test_agentic_project_http_exposes_backend_job_and_report_contract(tmp_path: Path):
    image = tmp_path / "cover.png"
    image.write_bytes(b"png")
    app = Flask(__name__)
    app.register_blueprint(bp)
    client = app.test_client()
    created = client.post("/agentic-projects/xhs-publisher/jobs", json={"account_key": "a", "title": "t", "body": "b", "images": [str(image)], "mode": "draft"})
    assert created.status_code == 200
    job_id = created.json["data"]["id"]
    fetched = client.get(f"/agentic-projects/jobs/{job_id}")
    assert fetched.status_code == 200
    assert fetched.json["data"]["kind"] == "xhs_browser_publish"
    artifacts = client.get(f"/agentic-projects/jobs/{job_id}/artifacts")
    assert artifacts.status_code == 200
    assert artifacts.json["data"][0]["name"] == "login_qr"
    cancelled = client.post(f"/agentic-projects/jobs/{job_id}/cancel", json={"reason": "test"})
    assert cancelled.status_code == 200
    assert cancelled.json["data"]["status"] == "cancelled"
