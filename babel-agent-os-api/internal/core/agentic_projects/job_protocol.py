"""Small durable-ish job protocol shared by browser and code workers.

Workers are deliberately external to the Flask process.  This store keeps
state and artifact metadata only; it never starts a browser or shell process.
The JSON file backend makes local API acceptance reproducible while callers can
replace it with Redis/Celery at the application boundary later.
"""

from __future__ import annotations

import json
import threading
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class JobRecord:
    id: str
    kind: str
    status: str
    state: dict[str, Any] = field(default_factory=dict)
    artifacts: list[dict[str, Any]] = field(default_factory=list)
    error: str = ""
    created_at: str = field(default_factory=_now)
    updated_at: str = field(default_factory=_now)


class JobStore:
    """Thread-safe job state with ``start/status/resume/cancel/artifacts``.

    ``path`` is optional for unit tests and can point at the configured local
    storage directory in production.  Writes are atomic so a worker restart
    cannot leave a half-written JSON state file.
    """

    def __init__(self, path: Path | str | None = None):
        self.path = Path(path).expanduser() if path else None
        self._lock = threading.RLock()
        self._jobs: dict[str, JobRecord] = {}
        self._load()

    def start(self, kind: str, *, state: dict[str, Any] | None = None) -> JobRecord:
        if not kind or not kind.strip():
            raise ValueError("job kind is required")
        with self._lock:
            record = JobRecord(id=str(uuid4()), kind=kind, status="queued", state=state or {})
            self._jobs[record.id] = record
            self._flush()
            return record

    def get(self, job_id: str) -> JobRecord:
        with self._lock:
            try:
                return self._jobs[job_id]
            except KeyError as exc:
                raise KeyError(f"unknown job: {job_id}") from exc

    def update(self, job_id: str, *, status: str | None = None, state: dict[str, Any] | None = None,
               error: str | None = None) -> JobRecord:
        with self._lock:
            record = self.get(job_id)
            if status:
                record.status = status
            if state:
                record.state.update(state)
            if error is not None:
                record.error = error
            record.updated_at = _now()
            self._flush()
            return record

    def add_artifact(self, job_id: str, artifact: dict[str, Any]) -> JobRecord:
        if not artifact.get("name"):
            raise ValueError("artifact name is required")
        with self._lock:
            record = self.get(job_id)
            record.artifacts.append(dict(artifact))
            record.updated_at = _now()
            self._flush()
            return record

    def resume(self, job_id: str, *, state: dict[str, Any] | None = None) -> JobRecord:
        return self.update(job_id, status="running", state=state)

    def cancel(self, job_id: str, *, reason: str = "cancelled by user") -> JobRecord:
        return self.update(job_id, status="cancelled", error=reason)

    def artifacts(self, job_id: str) -> list[dict[str, Any]]:
        return list(self.get(job_id).artifacts)

    def dump(self, job_id: str) -> dict[str, Any]:
        return asdict(self.get(job_id))

    def _load(self) -> None:
        if not self.path or not self.path.exists():
            return
        try:
            payload = json.loads(self.path.read_text(encoding="utf-8"))
            self._jobs = {item["id"]: JobRecord(**item) for item in payload.get("jobs", [])}
        except (OSError, ValueError, TypeError, KeyError):
            # Corrupt local state must not prevent a new API process from
            # starting; callers receive a clean store and can inspect logs.
            self._jobs = {}

    def _flush(self) -> None:
        if not self.path:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp = self.path.with_suffix(self.path.suffix + ".tmp")
        temp.write_text(json.dumps({"jobs": [asdict(x) for x in self._jobs.values()]}, ensure_ascii=False, indent=2), encoding="utf-8")
        temp.replace(self.path)
