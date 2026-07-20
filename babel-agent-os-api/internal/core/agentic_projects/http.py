"""Backend JSON endpoints for sections 12, 19 and 20.

These routes expose job state and reports for the existing workbench/API
consumers.  They do not launch a browser, shell, git client or frontend.
"""

from __future__ import annotations

import os
from pathlib import Path

from flask import Blueprint, jsonify, request

from .job_protocol import JobStore
from .security_guardian import SecurityGuardianService
from .secret_auditor import SecretAuditorService
from .xhs_publisher import XhsPublisherService
from .business_line import BusinessLineService


bp = Blueprint("agentic-projects", __name__, url_prefix="/agentic-projects")
_store = JobStore(os.getenv("AGENTIC_PROJECT_JOB_STORE"))
_xhs = XhsPublisherService(_store)
_secrets = SecretAuditorService(_store)
_guardian = SecurityGuardianService(_store)
_business = BusinessLineService(_store)


def _ok(payload):
    return jsonify({"data": payload})


def _bad(exc):
    return jsonify({"error": str(exc)}), 400


@bp.post("/xhs-publisher/jobs")
def start_xhs_job():
    try:
        data = request.get_json(silent=True) or {}
        return _ok(_xhs.start(**data))
    except (KeyError, TypeError, ValueError) as exc:
        return _bad(exc)


@bp.post("/xhs-publisher/jobs/<job_id>/resume")
def resume_xhs_job(job_id: str):
    try:
        return _ok(_xhs.resume_after_scan(job_id, login_confirmed=bool((request.get_json(silent=True) or {}).get("login_confirmed"))))
    except (KeyError, TypeError, ValueError) as exc:
        return _bad(exc)


@bp.post("/xhs-publisher/jobs/<job_id>/approve")
def approve_xhs_job(job_id: str):
    try:
        return _ok(_xhs.approve(job_id, decision=(request.get_json(silent=True) or {}).get("decision", "")))
    except (KeyError, TypeError, ValueError) as exc:
        return _bad(exc)


@bp.post("/xhs-publisher/jobs/<job_id>/complete")
def complete_xhs_job(job_id: str):
    try:
        data = request.get_json(silent=True) or {}
        return _ok(_xhs.complete_from_worker(job_id, result=data.get("result", ""), artifacts=data.get("artifacts", [])))
    except (KeyError, TypeError, ValueError) as exc:
        return _bad(exc)


@bp.post("/secret-auditor/scan")
def scan_secrets():
    try:
        data = request.get_json(silent=True) or {}
        return _ok(_secrets.scan(Path(data.get("repository", ""))))
    except (KeyError, TypeError, ValueError) as exc:
        return _bad(exc)


@bp.post("/secret-auditor/jobs/<job_id>/repair-preview")
def secret_repair_preview(job_id: str):
    try:
        data = request.get_json(silent=True) or {}
        return _ok(_secrets.repair_preview(job_id, proposed_changes=data.get("proposed_changes", [])))
    except (KeyError, TypeError, ValueError) as exc:
        return _bad(exc)


@bp.post("/secret-auditor/jobs/<job_id>/approve-publish")
def secret_approve_publish(job_id: str):
    try:
        data = request.get_json(silent=True) or {}
        return _ok(_secrets.approve_publish(job_id, approved=bool(data.get("approved"))))
    except (KeyError, TypeError, ValueError) as exc:
        return _bad(exc)


@bp.post("/security-guardian/audit")
def guardian_audit():
    try:
        data = request.get_json(silent=True) or {}
        return _ok(_guardian.audit(data.get("roots", []), scope=data.get("scope", "platform")))
    except (KeyError, TypeError, ValueError) as exc:
        return _bad(exc)


@bp.post("/security-guardian/jobs/<job_id>/recommendations")
def guardian_recommendations(job_id: str):
    try:
        return _ok(_guardian.generate_recommendations(job_id))
    except (KeyError, TypeError, ValueError) as exc:
        return _bad(exc)


@bp.post("/security-guardian/jobs/<job_id>/confirm-remediation")
def guardian_confirm(job_id: str):
    try:
        data = request.get_json(silent=True) or {}
        return _ok(_guardian.confirm_remediation(job_id, actor=data.get("actor", ""), notes=data.get("notes", "")))
    except (KeyError, TypeError, ValueError) as exc:
        return _bad(exc)


@bp.post("/security-guardian/jobs/<job_id>/verify")
def guardian_verify(job_id: str):
    try:
        data = request.get_json(silent=True) or {}
        return _ok(_guardian.verify(job_id, passed=bool(data.get("passed")), evidence=data.get("evidence", {})))
    except (KeyError, TypeError, ValueError) as exc:
        return _bad(exc)


@bp.post("/business/<project_key>/runs")
def start_business_run(project_key: str):
    """Validate or explicitly execute sections 13-15 through a Worker contract."""
    try:
        data = request.get_json(silent=True) or {}
        validate_only = bool(data.pop("validate_only", True))
        return _ok(_business.start(project_key, validate_only=validate_only, **data))
    except (KeyError, TypeError, ValueError) as exc:
        return _bad(exc)


@bp.get("/jobs/<job_id>")
def get_job(job_id: str):
    try:
        return _ok(_store.dump(job_id))
    except KeyError as exc:
        return _bad(exc)


@bp.post("/jobs/<job_id>/cancel")
def cancel_job(job_id: str):
    try:
        data = request.get_json(silent=True) or {}
        return _ok(_store.cancel(job_id, reason=str(data.get("reason") or "cancelled by user")))
    except KeyError as exc:
        return _bad(exc)


@bp.get("/jobs/<job_id>/artifacts")
def get_job_artifacts(job_id: str):
    try:
        return _ok(_store.artifacts(job_id))
    except KeyError as exc:
        return _bad(exc)


def register_agentic_project_routes(app):
    """Register routes from the existing application bootstrap."""
    app.register_blueprint(bp)
