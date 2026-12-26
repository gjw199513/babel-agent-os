#!/usr/bin/env python3
# pyright: reportCallIssue=false, reportArgumentType=false
"""Read back the two registered cases through the Workbench service."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from uuid import UUID

from sqlalchemy import select

API_ROOT = Path(__file__).resolve().parents[1]
if str(API_ROOT) not in sys.path:
    sys.path.insert(0, str(API_ROOT))

from app.http.app import app
from internal.extension.database_extension import db
from internal.model import Account, WorkbenchProject
from internal.service.data_asset_service import DataAssetService
from internal.service.workbench_service import WorkbenchService


ACCOUNT_NAME = "gjw199513"
PROJECT_NAMES = ("[部分 TODO] GitHub 密钥巡检与自愈", "[部分 TODO] Security Guardian")


def main() -> list[dict]:
    with app.app_context():
        account = db.session.execute(select(Account).where(Account.name == ACCOUNT_NAME)).scalar_one()
        workbench = WorkbenchService(db)
        data_assets = DataAssetService(db)
        results = []
        for name in PROJECT_NAMES:
            project = db.session.execute(select(WorkbenchProject).where(
                WorkbenchProject.owner_id == account.id,
                WorkbenchProject.name == name,
            )).scalar_one()
            payload = workbench.get_project(project.id, account)
            refs = payload["assets"]
            sop = next(item for item in refs if item["asset_type"] == "data_asset")
            # Workbench returns ``id`` for the project-reference row and
            # ``asset_id`` for the actual data asset; use the latter for the
            # data-asset service contract.
            rows = data_assets.get_rows(UUID(sop["asset_id"]), account)
            assert rows["paginator"]["total_record"] >= 1
            assert {"data_asset", "prompt", "workflow", "solution_asset"} <= {item["asset_type"] for item in refs}
            results.append({"project": name, "asset_types": [item["asset_type"] for item in refs], "sop": sop["name"], "sop_rows": rows["paginator"]["total_record"]})
        print(json.dumps(results, ensure_ascii=False, indent=2))
        return results


if __name__ == "__main__":
    main()
