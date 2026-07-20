"""XHS publisher orchestration without embedding a browser in Flask."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .job_protocol import JobStore


class XhsPublisherService:
    """State machine for the section 12 workflow.

    The worker is an integration boundary: an external Playwright worker owns
    the persistent Chromium session and reports QR/screenshot/DOM artifacts.
    This service only validates input and controls human approval transitions.
    """

    def __init__(self, store: JobStore):
        self.store = store

    def start(self, *, account_key: str, title: str, body: str, images: list[str], mode: str = "draft") -> dict[str, Any]:
        if not account_key.strip() or not title.strip() or not body.strip():
            raise ValueError("account_key, title and body are required")
        if mode not in {"draft", "publish"}:
            raise ValueError("mode must be draft or publish")
        image_paths = [Path(item).expanduser() for item in images]
        if not image_paths:
            raise ValueError("at least one image is required")
        missing = [str(path) for path in image_paths if not path.is_file()]
        if missing:
            raise ValueError(f"image files do not exist: {missing}")
        record = self.store.start("xhs_browser_publish", state={
            "account_key": account_key,
            "title": title,
            "body": body,
            "images": [str(path.resolve()) for path in image_paths],
            "mode": mode,
            "login": "unknown",
            "approval": "pending",
            "worker": "external-playwright",
        })
        self.store.update(record.id, status="awaiting_login")
        self.store.add_artifact(record.id, {"name": "login_qr", "kind": "qr", "status": "pending", "browser_started": False})
        return self.store.dump(record.id)

    def resume_after_scan(self, job_id: str, *, login_confirmed: bool) -> dict[str, Any]:
        if not login_confirmed:
            raise ValueError("login_confirmed must be true to resume")
        self.store.update(job_id, status="preview_pending", state={"login": "confirmed"})
        self.store.add_artifact(job_id, {"name": "preview", "kind": "browser_preview", "status": "pending", "browser_started": False})
        return self.store.dump(job_id)

    def approve(self, job_id: str, *, decision: str) -> dict[str, Any]:
        if decision not in {"draft", "publish", "cancel"}:
            raise ValueError("decision must be draft, publish or cancel")
        if decision == "cancel":
            return self.store.dump(self.store.cancel(job_id).id)
        self.store.update(job_id, status="publish_ready", state={"approval": decision})
        return self.store.dump(job_id)

    def complete_from_worker(self, job_id: str, *, result: str, artifacts: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        if result not in {"draft_saved", "published"}:
            raise ValueError("result must be draft_saved or published")
        for artifact in artifacts or []:
            self.store.add_artifact(job_id, artifact)
        self.store.update(job_id, status="succeeded", state={"result": result})
        return self.store.dump(job_id)
