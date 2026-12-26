#!/usr/bin/env python
"""Seed the three assigned section-12/19/20 projects into Workbench.

This command only reads the named solution registry; it does not inspect or
import the unrelated GitHub 20-project research list.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

API_ROOT = Path(__file__).resolve().parents[1]
if str(API_ROOT) not in sys.path:
    sys.path.insert(0, str(API_ROOT))

from sqlalchemy import select

from app.http.app import app
from internal.core.agentic_projects.asset_registry import register_all
from internal.extension.database_extension import db
from internal.model import Account


ACCOUNT_NAME = "gjw199513"


def main() -> list[dict]:
    with app.app_context():
        account = db.session.execute(select(Account).where(Account.name == ACCOUNT_NAME)).scalar_one()
        result = register_all(account.id)
        output = {"account": ACCOUNT_NAME, "source": "Babel-AgentOS复刻第12-20节项目可行性方案.md", "projects": result}
        path = API_ROOT / "docs/tests/20260717-agentic-12-20-安全线项目资产登记结果.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(output, ensure_ascii=False, indent=2))
        return result


if __name__ == "__main__":
    main()
