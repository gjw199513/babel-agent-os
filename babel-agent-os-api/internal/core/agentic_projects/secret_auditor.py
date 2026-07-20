"""Read-only first-stage GitHub Secret Auditor.

The auditor never clones, edits, commits or pushes.  A later Git Workspace
Worker can consume the report and create a repair preview behind approval.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any, Iterable

from .job_protocol import JobStore


DEFAULT_SECRET_PATTERNS = (
    ("github_pat", re.compile(r"\bgh[pousr]_[A-Za-z0-9_]{20,}\b")),
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("generic_assignment", re.compile(r"(?i)\b(api[_-]?key|token|password|secret)\s*[:=]\s*['\"][^'\"]{8,}['\"]")),
    ("private_key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
)
DEFAULT_IGNORES = {".git", ".venv", "node_modules", "__pycache__", ".pytest_cache"}


def _redact(value: str) -> str:
    if len(value) <= 8:
        return "***"
    return f"{value[:8]}***{value[-4:]}"


class SecretAuditorService:
    def __init__(self, store: JobStore, patterns: Iterable[tuple[str, re.Pattern[str]]] = DEFAULT_SECRET_PATTERNS):
        self.store = store
        self.patterns = tuple(patterns)

    def scan(self, repository: str | Path) -> dict[str, Any]:
        root = Path(repository).expanduser().resolve()
        if not root.is_dir() or (root / ".git").exists() and not (root / ".git").is_dir():
            raise ValueError("repository must be an existing directory (a checked-out snapshot is sufficient)")
        record = self.store.start("github_secret_audit", state={"repository": str(root), "stage": "read_only_scan", "allow_push": False})
        findings: list[dict[str, Any]] = []
        scanned = 0
        for path in self._iter_files(root):
            scanned += 1
            try:
                text = path.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            for rule, pattern in self.patterns:
                for match in pattern.finditer(text):
                    line = text.count("\n", 0, match.start()) + 1
                    findings.append({
                        "rule": rule,
                        "path": str(path.relative_to(root)),
                        "line": line,
                        "match": _redact(match.group(0)),
                        "sha256": digest,
                        "severity": "high" if rule in {"private_key", "github_pat", "aws_access_key"} else "medium",
                    })
        report = {"repository": str(root), "scanned_files": scanned, "findings": findings, "read_only": True, "allow_push": False}
        self.store.add_artifact(record.id, {"name": "secret-audit-report.json", "kind": "report", "payload": report})
        self.store.update(record.id, status="succeeded", state={"stage": "read_only_scan", "finding_count": len(findings)})
        return self.store.dump(record.id)

    def repair_preview(self, job_id: str, *, proposed_changes: list[dict[str, Any]]) -> dict[str, Any]:
        """Record an isolated, non-publishing proposal for human review."""
        record = self.store.get(job_id)
        if record.kind != "github_secret_audit":
            raise ValueError("job is not a secret audit")
        self.store.add_artifact(job_id, {"name": "repair-preview.json", "kind": "diff", "changes": proposed_changes, "applied": False})
        self.store.update(job_id, status="awaiting_approval", state={"stage": "repair_preview", "allow_push": False})
        return self.store.dump(job_id)

    def approve_publish(self, job_id: str, *, approved: bool) -> dict[str, Any]:
        if not approved:
            return self.store.dump(self.store.cancel(job_id, reason="publish approval denied").id)
        self.store.update(job_id, status="publish_approved", state={"stage": "controlled_publish", "allow_push": True, "publish_mode": "branch_or_pr"})
        return self.store.dump(job_id)

    def _iter_files(self, root: Path):
        for path in root.rglob("*"):
            if not path.is_file() or any(part in DEFAULT_IGNORES for part in path.parts):
                continue
            if path.stat().st_size > 2_000_000:
                continue
            yield path
