#!/usr/bin/env python3
"""Attach native conversational entries to the already-seeded Agentic AI cases."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from sqlalchemy import select

API_ROOT = Path(__file__).resolve().parents[1]
if str(API_ROOT) not in sys.path:
    sys.path.insert(0, str(API_ROOT))

from app.http.app import app
from internal.core.agentic_ai_chat_services import register_case_chat_services
from internal.extension.database_extension import db
from internal.model import Account
from scripts.verify_agentic_ai_cases_12_20_assets import verify_registered_projects


ACCOUNT_NAME = "gjw199513"
SUMMARY_PATH = API_ROOT / "docs/agentic-ai-cases/20260718-1558-chat-service-workbench-verification.json"


def main() -> dict:
    with app.app_context():
        account = db.session.execute(select(Account).where(Account.name == ACCOUNT_NAME)).scalar_one()
        services = register_case_chat_services(account)
        verification = verify_registered_projects(account)
        result = {"account": account.name, "chat_services": services, "workbench_verification": verification}
        SUMMARY_PATH.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return result


if __name__ == "__main__":
    main()
