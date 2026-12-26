#!/usr/bin/env python3
"""Create and locally execute lessons 15, 16--17 and 18 case-lab assets."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from sqlalchemy import select

API_ROOT = Path(__file__).resolve().parents[1]
if str(API_ROOT) not in sys.path:
    sys.path.insert(0, str(API_ROOT))

from app.http.app import app
from internal.core.agentic_ai_case_labs import register_case_labs
from internal.extension.database_extension import db
from internal.model import Account


def main() -> list[dict]:
    with app.app_context():
        account = db.session.execute(select(Account).where(Account.name == "gjw199513")).scalar_one()
        output = API_ROOT / "docs/agentic-ai-cases/20260718-lessons15-18-run-evidence"
        rows = register_case_labs(account, output)
        manifest = {"account": account.name, "output_root": str(output), "projects": rows}
        path = output / "asset_registration.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(manifest, ensure_ascii=False, indent=2))
        return rows


if __name__ == "__main__":
    main()
