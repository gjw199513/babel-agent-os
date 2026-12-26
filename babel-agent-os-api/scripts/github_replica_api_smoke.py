#!/usr/bin/env python
"""Backend-only API smoke test for the persisted GitHub replica project."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

# Running ``python scripts/<name>.py`` sets ``sys.path[0]`` to ``scripts``;
# add the API root so the same documented command works without PYTHONPATH.
API_ROOT = Path(__file__).resolve().parents[1]
if str(API_ROOT) not in sys.path:
    sys.path.insert(0, str(API_ROOT))

from app.http.app import app
from internal.extension.database_extension import db
from internal.model import Account
from internal.service import JwtService


def main() -> dict:
    with app.app_context():
        account = db.session.query(Account).filter_by(name="gjw199513").one()
        token = JwtService.generate_token({
            "sub": str(account.id),
            "iss": "babel-agent-os",
            "exp": int((datetime.now() + timedelta(days=1)).timestamp()),
        })
        with app.test_client() as client:
            client.environ_base["HTTP_AUTHORIZATION"] = f"Bearer {token}"
            checks = []
            for path in (
                "/workbench/projects",
                "/workbench/assets/search?search_word=GitHub",
                "/workbench/categories/workflow",
                "/chat-services",
                "/builtin-tools",
            ):
                response = client.get(path)
                payload = response.get_json(silent=True) or {}
                checks.append({
                    "path": path,
                    "status_code": response.status_code,
                    "response_code": payload.get("code"),
                    "success": response.status_code == 200 and payload.get("code") == "success",
                })
                if path == "/workbench/projects":
                    projects = payload.get("data") or []
                    target = next(item for item in projects if item.get("name") == "GitHub 工具复刻全量项目")
                    checks[-1]["project_asset_count"] = target.get("asset_count")
                elif path.startswith("/workbench/assets/search"):
                    items = payload.get("data") or []
                    checks[-1]["result_count"] = len(items)
                    checks[-1]["asset_types"] = sorted({item.get("asset_type") for item in items})
                elif path == "/workbench/categories/workflow":
                    categories = payload.get("data") or []
                    checks[-1]["github_category_counts"] = {
                        item["name"]: len(item.get("asset_ids") or [])
                        for item in categories
                        if item.get("name") in {"文档与知识处理", "图表与内容生成", "代码与自动化"}
                    }
                elif path == "/chat-services":
                    items = (payload.get("data") or {}).get("list") or []
                    checks[-1]["github_service_names"] = [
                        item["name"] for item in items if item.get("name", "").startswith("GitHub复刻服务｜")
                    ]
            result = {"account": "gjw199513", "backend_only": True, "checks": checks}
            output = Path("docs/tests/20260717-GitHub工具复刻后端API验收结果.json")
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(json.dumps(result, ensure_ascii=False, indent=2))
            assert all(check["success"] for check in checks)
            return result


if __name__ == "__main__":
    main()
