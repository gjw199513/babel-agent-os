#!/usr/bin/env python3
"""Register and verify the eight Agentic AI course projects as one batch.

This is deliberately a thin composition layer.  The case modules remain the
owners of their complete SOP, dual-workflow, local-run and comparison logic;
this command gives operators one idempotent entry point for placing every
reference case into its own Workbench project for the same account.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from sqlalchemy import select

API_ROOT = Path(__file__).resolve().parents[1]
if str(API_ROOT) not in sys.path:
    sys.path.insert(0, str(API_ROOT))

from app.http.app import app
from internal.core.agentic_ai_chat_services import register_case_chat_services
from internal.core.agentic_ai_business.cases_12_14 import (
    default_sample_inputs,
    register_cases_12_14,
)
from internal.core.agentic_ai_case_labs import register_case_labs
from internal.core.agentic_projects.case19_20 import CASE_SPECS as SECURITY_CASE_SPECS
from internal.extension.database_extension import db
from internal.model import Account
from scripts.seed_agentic_case19_20_full_chain import register_case as register_security_case
from scripts.verify_agentic_ai_cases_12_20_assets import verify_registered_projects


ACCOUNT_NAME = "gjw199513"
EVIDENCE_ROOT = API_ROOT / "docs/agentic-ai-cases/20260718-lessons15-18-run-evidence"
SUMMARY_PATH = API_ROOT / "docs/agentic-ai-cases/20260718-lessons12-20-seed-and-workbench-verification.json"


def _account() -> Account:
    return db.session.execute(select(Account).where(Account.name == ACCOUNT_NAME)).scalar_one()


def register_all_cases(account: Account) -> list[dict[str, Any]]:
    """Run all owned registrations and return the eight project packages."""
    first = register_cases_12_14(account, default_sample_inputs())
    middle = register_case_labs(account, EVIDENCE_ROOT)
    final = [register_security_case(account, key) for key in SECURITY_CASE_SPECS]
    packages = [*first, *middle, *final]
    if len(packages) != 8:
        raise RuntimeError(f"expected 8 Agentic AI projects, got {len(packages)}")
    chat_services = register_case_chat_services(account)
    by_project = {item["project"]: item for item in chat_services}
    for package in packages:
        project_name = package.get("name") or package.get("project_name")
        if project_name in by_project:
            package["chat_service"] = by_project[project_name]
    return packages


def main() -> dict[str, Any]:
    with app.app_context():
        account = _account()
        packages = register_all_cases(account)
        verification = verify_registered_projects(account)
        result = {
            "account": account.name,
            "project_count": len(packages),
            "projects": packages,
            "workbench_verification": verification,
        }
        SUMMARY_PATH.parent.mkdir(parents=True, exist_ok=True)
        SUMMARY_PATH.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return result


if __name__ == "__main__":
    main()
