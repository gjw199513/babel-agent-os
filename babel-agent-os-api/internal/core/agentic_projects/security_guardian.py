"""Read-only evidence, redaction and governance state for Security Guardian."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

from .job_protocol import JobStore


SECRET_KEY = re.compile(r"(?i)(api[_-]?key|token|password|secret|private[_-]?key)")
SECRET_VALUE = re.compile(r"(?i)(gh[pousr]_[A-Za-z0-9_]{20,}|AKIA[0-9A-Z]{16}|-----BEGIN [^-]+ PRIVATE KEY-----)")


def redact(value: Any) -> Any:
    """Copy a JSON-like value while masking secret keys and token patterns."""
    if isinstance(value, dict):
        return {key: "***REDACTED***" if SECRET_KEY.search(str(key)) else redact(item) for key, item in value.items()}
    if isinstance(value, list):
        return [redact(item) for item in value]
    if isinstance(value, str):
        return SECRET_VALUE.sub("***REDACTED***", value)
    return value


class SecurityGuardianService:
    STATUSES = {"detected", "recommendation_generated", "remediation_confirmed", "verified"}

    def __init__(self, store: JobStore):
        self.store = store

    def audit(self, roots: list[str | Path], *, scope: str = "platform") -> dict[str, Any]:
        if not roots:
            raise ValueError("at least one audit root is required")
        record = self.store.start("security_guardian_audit", state={"scope": scope, "status": "detected", "read_only": True})
        evidence: list[dict[str, Any]] = []
        risks: list[dict[str, Any]] = []
        for raw_root in roots:
            root = Path(raw_root).expanduser().resolve()
            if not root.exists():
                risks.append({"rule": "missing_scope", "path": str(root), "severity": "medium"})
                continue
            paths = [root] if root.is_file() else [item for item in root.rglob("*") if item.is_file()]
            for path in paths:
                if any(part in {".git", "__pycache__", "node_modules"} for part in path.parts):
                    continue
                try:
                    raw = path.read_bytes()
                except OSError:
                    continue
                evidence.append({"path": str(path), "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)})
                if path.suffix.lower() in {".json", ".yaml", ".yml", ".toml", ".env"}:
                    text = raw.decode("utf-8", errors="replace")
                    if SECRET_VALUE.search(text) or re.search(r"(?i)(api[_-]?key|token|password|secret)\s*[:=]", text):
                        risks.append({"rule": "secret_in_configuration", "path": str(path), "severity": "high"})
        payload = {"scope": scope, "evidence": evidence, "risks": risks, "redacted": True, "read_only": True}
        self.store.add_artifact(record.id, {"name": "evidence.json", "kind": "evidence", "payload": redact(payload)})
        self.store.update(record.id, state={"finding_count": len(risks)})
        return self.store.dump(record.id)

    def generate_recommendations(self, job_id: str) -> dict[str, Any]:
        record = self.store.get(job_id)
        evidence = next((item.get("payload", {}) for item in record.artifacts if item.get("name") == "evidence.json"), {})
        recommendations = [{"risk": risk, "action": "rotate_or_remove_secret_and_re-run_audit"} for risk in evidence.get("risks", [])]
        self.store.add_artifact(job_id, {"name": "governance-recommendations.json", "kind": "recommendation", "payload": recommendations})
        self.store.update(job_id, state={"status": "recommendation_generated"})
        return self.store.dump(job_id)

    def confirm_remediation(self, job_id: str, *, actor: str, notes: str = "") -> dict[str, Any]:
        if not actor.strip():
            raise ValueError("actor is required")
        self.store.update(job_id, state={"status": "remediation_confirmed", "remediation": {"actor": actor, "notes": notes}})
        return self.store.dump(job_id)

    def verify(self, job_id: str, *, passed: bool, evidence: dict[str, Any] | None = None) -> dict[str, Any]:
        if not passed:
            self.store.update(job_id, state={"status": "detected"}, error="verification failed")
            return self.store.dump(job_id)
        self.store.add_artifact(job_id, {"name": "verification.json", "kind": "verification", "payload": redact(evidence or {})})
        self.store.update(job_id, status="succeeded", state={"status": "verified"}, error="")
        return self.store.dump(job_id)
