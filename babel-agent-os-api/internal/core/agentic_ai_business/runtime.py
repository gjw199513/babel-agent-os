"""Pure backend validation and run-evidence contracts for sections 13-15.

This module intentionally has no Flask, browser, or frontend dependency.  It
is used by Worker adapters and by API acceptance tests to ensure a project
manifest cannot claim completion before its required deterministic artifacts
and external-system read-back evidence are available.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Iterable


REQUIRED_MANIFEST_KEYS = {
    "manifest_version",
    "project_key",
    "plan_path",
    "plan_section",
    "source_dir",
    "scope",
    "assets",
    "acceptance_rules",
}
REQUIRED_ROLES = {"workflow", "skill", "agent", "worker", "config_schema", "manifest"}


def _text(value: Any) -> str:
    return str(value or "").strip()


def validate_manifest(manifest: dict[str, Any]) -> dict[str, Any]:
    """Validate the portable solution manifest used by Workbench packaging."""
    errors: list[str] = []
    if not isinstance(manifest, dict):
        return {"valid": False, "errors": ["manifest must be an object"]}
    missing = sorted(REQUIRED_MANIFEST_KEYS - set(manifest))
    if missing:
        errors.append("missing keys: " + ", ".join(missing))
    if _text(manifest.get("scope")) != "backend_api_only":
        errors.append("scope must be backend_api_only")
    if manifest.get("browser_tests") is True:
        errors.append("browser_tests must remain false for backend lane")
    assets = manifest.get("assets")
    if not isinstance(assets, list) or not assets:
        errors.append("assets must be a non-empty list")
        assets = []
    roles = {_text(item.get("role")) for item in assets if isinstance(item, dict)}
    missing_roles = sorted(REQUIRED_ROLES - roles)
    if missing_roles:
        errors.append("missing asset roles: " + ", ".join(missing_roles))
    for index, item in enumerate(assets):
        if not isinstance(item, dict):
            errors.append(f"assets[{index}] must be an object")
            continue
        if not _text(item.get("asset_type")) or not _text(item.get("asset_id")):
            errors.append(f"assets[{index}] requires asset_type and asset_id")
    acceptance = manifest.get("acceptance_rules")
    if not isinstance(acceptance, list) or not acceptance:
        errors.append("acceptance_rules must be a non-empty list")
    return {"valid": not errors, "errors": errors, "asset_count": len(assets), "roles": sorted(roles)}


def build_run_receipt(
    project_key: str,
    *,
    status: str,
    artifacts: Iterable[str] = (),
    readback: dict[str, Any] | None = None,
    errors: Iterable[str] = (),
    run_id: str | None = None,
) -> dict[str, Any]:
    """Create a stable Worker receipt consumed by backend/API clients.

    ``succeeded`` is deliberately strict: callers must provide at least one
    artifact and an explicit successful read-back (or ``readback_required``
    false for purely local flows).  A write plan without read-back therefore
    remains ``pending_readback`` instead of being reported as completed.
    """
    normalized_artifacts = [_text(path) for path in artifacts if _text(path)]
    readback_payload = dict(readback or {})
    readback_ok = bool(readback_payload.get("ok"))
    readback_required = bool(readback_payload.get("required", False))
    normalized_errors = [_text(error) for error in errors if _text(error)]
    final_status = _text(status) or "failed"
    if final_status == "succeeded" and (not normalized_artifacts or (readback_required and not readback_ok)):
        final_status = "pending_readback" if readback_required and not readback_ok else "failed"
        if readback_required and not readback_ok:
            normalized_errors.append("external write requires successful read-back evidence")
        elif not normalized_artifacts:
            normalized_errors.append("succeeded receipt requires at least one artifact")
    return {
        "run_id": run_id or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        "project_key": _text(project_key),
        "status": final_status,
        "artifacts": normalized_artifacts,
        "readback": readback_payload,
        "errors": normalized_errors,
        "completed": final_status == "succeeded",
        "backend_only": True,
    }
