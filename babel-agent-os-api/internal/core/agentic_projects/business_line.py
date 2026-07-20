"""Backend job boundary for plan sections 13-15.

The API validates and records a run contract; an external Worker may execute
the source project's CLI and append artifacts later.  ``validate_only`` is
the default so API calls are deterministic and never require browser, OCR
model, scheduler, or frontend state.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import Any

from ..agentic_ai_business.runtime import build_run_receipt
from .job_protocol import JobStore


ROOT = Path(__file__).resolve().parents[4]
SOURCE_ROOT = ROOT / "babel-agent-os-website-research" / "agentic-ai"
PROJECTS = {
    "crm_assistant": {
        "section": 15,
        "source_dir": SOURCE_ROOT / "CRM-Assistant",
        "worker": "CRM Assistant｜DOCX 与 CRM Worker",
        "required": ("meeting_doc",),
    },
    "financial_automation": {
        "section": 13,
        "source_dir": SOURCE_ROOT / "financial-automation",
        "worker": "Financial Automation｜OCR 与飞书 Worker",
        "required": ("receipts",),
    },
    "morning_newspaper": {
        "section": 14,
        "source_dir": SOURCE_ROOT / "morning-newspaper",
        "worker": "Morning Newspaper｜采集与发布 Worker",
        "required": ("run_date",),
    },
}


class BusinessLineService:
    def __init__(self, store: JobStore):
        self.store = store

    def start(self, project_key: str, *, validate_only: bool = True, **payload: Any) -> dict[str, Any]:
        spec = PROJECTS.get(str(project_key))
        if spec is None:
            raise ValueError(f"unsupported business project: {project_key}")
        self._validate_payload(spec, payload)
        source_dir: Path = spec["source_dir"]
        if not source_dir.is_dir():
            raise ValueError(f"source project does not exist: {source_dir}")
        record = self.store.start(
            f"{project_key}_backend_run",
            state={
                "project_key": project_key,
                "section": spec["section"],
                "worker": spec["worker"],
                "validate_only": bool(validate_only),
                "input": self._safe_payload(payload),
                "source_dir": str(source_dir),
                "browser_started": False,
            },
        )
        artifact_name = {
            "crm_assistant": "crm_packet.json",
            "financial_automation": "skill_result.json",
            "morning_newspaper": "run_summary.json",
        }[project_key]
        self.store.add_artifact(record.id, {"name": artifact_name, "kind": "expected_output", "status": "planned"})
        if validate_only:
            receipt = build_run_receipt(project_key, status="validated", artifacts=[artifact_name], readback={"required": False})
            self.store.update(record.id, status="validated", state={"receipt": receipt})
            return self.store.dump(record.id)

        # Reference execution is intentionally opt-in. CRM's local parser has
        # no external credentials; financial/morning workers may require OCR,
        # network or scheduled inputs and therefore remain queued for their
        # external Worker rather than being run inside the Flask process.
        if project_key != "crm_assistant":
            receipt = build_run_receipt(project_key, status="queued", artifacts=[artifact_name], readback={"required": True, "ok": False})
            self.store.update(record.id, status="awaiting_worker", state={"receipt": receipt})
            return self.store.dump(record.id)
        output_dir = Path(payload.get("output_dir") or source_dir / "runtime" / "agentos_api_runs" / record.id)
        output_dir.mkdir(parents=True, exist_ok=True)
        command = [
            sys.executable,
            str(source_dir / "scripts" / "crm_assistant.py"),
            "ingest-docx-to-bitable",
            "--docx-path",
            str(Path(payload["meeting_doc"]).expanduser().resolve()),
            "--output-dir",
            str(output_dir),
        ]
        completed = subprocess.run(command, cwd=str(source_dir), text=True, capture_output=True, check=False)
        artifacts = [str(path) for path in output_dir.rglob("crm_packet.json")]
        receipt = build_run_receipt(
            project_key,
            status="succeeded" if completed.returncode == 0 else "failed",
            artifacts=artifacts,
            readback={"required": False},
            errors=[] if completed.returncode == 0 else [completed.stderr[-2000:] or completed.stdout[-2000:]],
        )
        self.store.add_artifact(record.id, {"name": "crm_packet.json", "kind": "file", "status": receipt["status"], "path": artifacts[0] if artifacts else ""})
        self.store.update(record.id, status=receipt["status"], state={"receipt": receipt, "stdout": completed.stdout[-2000:], "stderr": completed.stderr[-2000:]})
        return self.store.dump(record.id)

    @staticmethod
    def _validate_payload(spec: dict[str, Any], payload: dict[str, Any]) -> None:
        for name in spec["required"]:
            value = payload.get(name)
            if value in (None, "", []):
                raise ValueError(f"{name} is required")
        if "meeting_doc" in payload:
            path = Path(str(payload["meeting_doc"])).expanduser()
            if not path.is_file() or path.suffix.lower() != ".docx":
                raise ValueError("meeting_doc must be an existing .docx file")
        if "receipts" in payload:
            paths = [Path(str(value)).expanduser() for value in payload["receipts"]]
            if not paths or any(not path.is_file() for path in paths):
                raise ValueError("receipts must contain existing files")

    @staticmethod
    def _safe_payload(payload: dict[str, Any]) -> dict[str, Any]:
        # Keep paths and user input visible for backend evidence but do not
        # echo secrets or arbitrary huge values into the job store.
        result: dict[str, Any] = {}
        for key, value in payload.items():
            if any(token in key.lower() for token in ("secret", "token", "password")):
                result[key] = "[redacted]"
            elif isinstance(value, list):
                result[key] = [str(item)[:512] for item in value[:20]]
            else:
                result[key] = str(value)[:2000]
        return result
