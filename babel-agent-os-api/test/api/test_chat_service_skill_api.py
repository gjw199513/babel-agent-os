import io
from pathlib import Path
import zipfile
import pytest

from internal.model import ChatService, ChatServiceSkill, Skill
from internal.entity.chat_service_entity import ChatServiceStatus
from internal.exception import ValidateErrorException
from internal.lib.id_generator import uuid7
from internal.service import ChatServiceSkillService
from app.http.module import injector
from uuid import UUID


def _zip():
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        archive.writestr("demo/SKILL.md", "---\nname: Demo\ndescription: demo skill\n---\n# Demo\n")
        archive.writestr("demo/references/guide.md", "按需读取")
    out.seek(0)
    return out


def _create_service(client):
    response = client.post("/chat-services", json={
        "name": "skill-chat",
        "icon": "https://cdn.example.com/icon.png",
        "description": "skill",
    })
    assert response.json["code"] == "success"
    return response.json["data"]["id"]


def test_chat_service_skill_isolated_copy_and_source_status(client, db):
    asset_response = client.post(
        "/skills",
        data={"file": (_zip(), "demo.zip"), "display_name": "资产 Demo"},
        content_type="multipart/form-data",
    )
    assert asset_response.json["code"] == "success"
    asset_id = asset_response.json["data"]["id"]
    service_id = _create_service(client)

    added = client.post(f"/chat-services/{service_id}/skills/from-asset", json={"skill_id": asset_id})
    assert added.json["code"] == "success"
    binding = added.json["data"]
    assert binding["source_status"] == "synced"
    root = Path(client.application.config["BABEL_AGENT_OS_LOCAL_FILES_DIR"]) / f"chat-services/{service_id}/skills/{binding['id']}"
    assert (root / "SKILL.md").is_file()

    runtime_index, runtime_tools = injector.get(ChatServiceSkillService).runtime_context(UUID(service_id), "auto")
    assert "Demo" in runtime_index
    assert "完整说明请调用 read_skill_file" in runtime_index
    assert "# Demo" in runtime_tools[0].invoke({"skill_id": binding["id"], "path": "SKILL.md"})

    app = db.session.query(ChatService).filter(ChatService.id == service_id).one()
    app.status = ChatServiceStatus.PUBLISHED
    app.chat_service_config_id = uuid7()
    db.session.flush()
    (root / "SKILL.md").write_text("---\nname: Demo\n---\n# service edit\n", encoding="utf-8")
    with pytest.raises(ValidateErrorException):
        injector.get(ChatServiceSkillService).runtime_context(UUID(service_id), "auto", require_published=True)
    db.session.refresh(app)
    assert app.status == ChatServiceStatus.DRAFT

    listed = client.get(f"/chat-services/{service_id}/skills")
    assert listed.json["data"][0]["id"] == binding["id"]
    config = client.post(
        f"/chat-services/{service_id}/draft-chat-service-config",
        json={"skill_reference_mode": "explicit", "skill_references": [binding["id"]]},
    )
    assert config.json["code"] == "success"
    assert client.get(f"/chat-services/{service_id}/draft-chat-service-config").json["data"]["skill_reference_mode"] == "explicit"

    asset = db.session.query(Skill).filter(Skill.id == asset_id).one()
    asset_root = Path(client.application.config["BABEL_AGENT_OS_LOCAL_FILES_DIR"]) / asset.storage_prefix
    (asset_root / "SKILL.md").write_text("---\nname: Demo\n---\n# changed\n", encoding="utf-8")
    changed = client.get(f"/chat-services/{service_id}/skills")
    assert changed.json["data"][0]["source_status"] == "update_available"
    assert "# service edit" in (root / "SKILL.md").read_text(encoding="utf-8")

    synced = client.post(f"/chat-services/{service_id}/skills/{binding['id']}/sync")
    assert synced.json["data"]["source_status"] == "synced"
    assert "# changed" in (root / "SKILL.md").read_text(encoding="utf-8")

    blocked_delete = client.post(f"/skills/{asset_id}/delete", json={})
    assert blocked_delete.json["code"] != "success"
    deleted = client.post(f"/skills/{asset_id}/delete", json={"confirm_referenced": True})
    assert deleted.json["code"] == "success"
    source_deleted = client.get(f"/chat-services/{service_id}/skills")
    assert source_deleted.json["data"][0]["source_status"] == "source_deleted"
    assert "# changed" in (root / "SKILL.md").read_text(encoding="utf-8")

    removed = client.post(f"/chat-services/{service_id}/skills/{binding['id']}/delete")
    assert removed.json["code"] == "success"
    assert not root.exists()
    assert db.session.query(ChatServiceSkill).filter(ChatServiceSkill.id == binding["id"]).count() == 0
