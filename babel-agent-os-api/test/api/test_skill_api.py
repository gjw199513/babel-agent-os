import base64
import io
import shutil
import uuid
import zipfile
from pathlib import Path

from internal.model import Skill, SkillVersion
from pkg.response import HttpCode


def _skill_zip():
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as archive:
        archive.writestr(
            "demo-skill/SKILL.md",
            "---\nname: 原始技能\ndescription: 测试技能\n---\n# 角色\n请安全处理任务\n",
        )
        archive.writestr("demo-skill/assets/example.txt", "asset")
        archive.writestr("demo-skill/references/guide.md", "reference")
        archive.writestr("demo-skill/adapters/hyperframe.py", "adapter")
        archive.writestr("demo-skill/blueprints/standard.md", "blueprint")
        archive.writestr("demo-skill/examples/sample.json", '{"example": true}')
        archive.writestr("demo-skill/README.md", "package notes")
    output.seek(0)
    return output


def test_skill_upload_version_diff_and_export(db, client):
    response = client.post(
        "/skills",
        data={"file": (_skill_zip(), "demo.zip"), "display_name": "我的技能"},
        content_type="multipart/form-data",
    )
    assert response.status_code == 200
    assert response.json["code"] == HttpCode.SUCCESS
    skill = response.json["data"]
    assert skill["display_name"] == "我的技能"
    assert {item["path"] for item in skill["draft_files"]} == {
        "SKILL.md",
        "assets/example.txt",
        "references/guide.md",
        "adapters/hyperframe.py",
        "blueprints/standard.md",
        "examples/sample.json",
        "README.md",
    }
    assert skill["static_scan_status"] == "completed"
    assert skill["default_version_id"] is None
    assert skill["workspace_path"].endswith("skills/我的技能")

    skill_id = skill["id"]
    stored_skill = db.session.query(Skill).filter(Skill.id == skill_id).one()
    assert stored_skill.draft_files == []
    assert stored_skill.storage_prefix == "skills/我的技能"
    workspace = Path(client.application.config["BABEL_AGENT_OS_LOCAL_FILES_DIR"]) / stored_skill.storage_prefix
    assert (workspace / "SKILL.md").is_file()
    commit = client.post(
        f"/skills/{skill_id}/versions", json={"commit_message": "初始版本"}
    )
    assert commit.status_code == 200
    version = commit.json["data"]
    assert version["version_number"] == 1
    assert version["is_default"] is True
    assert version["parent_version_id"] is None
    assert version["changed_file_count"] == 7

    detail = client.get(f"/skills/{skill_id}").json["data"]
    skill_md = next(
        item for item in detail["draft_files"] if item["path"] == "SKILL.md"
    )
    changed = base64.b64encode(
        "---\nname: 原始技能\n---\n# 角色\n请更安全地处理任务\n".encode()
    ).decode()
    skill_md["content"] = changed
    client.post(f"/skills/{skill_id}/draft", json={"files": detail["draft_files"]})
    second = client.post(
        f"/skills/{skill_id}/versions", json={"commit_message": "调整说明"}
    ).json["data"]
    assert second["parent_version_id"] == version["id"]
    assert second["changed_file_count"] == 1
    stored_second = (
        db.session.query(SkillVersion).filter(SkillVersion.id == second["id"]).one()
    )
    assert [item["path"] for item in stored_second.files] == ["SKILL.md"]
    assert stored_second.files[0]["encoding"] == "base64"
    assert stored_second.files[0]["content"]
    assert not (workspace.parent / "versions").exists()
    unchanged_manifest = next(
        item for item in second["manifest"] if item["path"] == "README.md"
    )
    assert unchanged_manifest["storage"] == "reference"
    assert unchanged_manifest["source_version_id"] == version["id"]
    diff = client.get(
        f"/skills/{skill_id}/diff",
        query_string={"from_version_id": version["id"], "to_version_id": second["id"]},
    )
    assert diff.status_code == 200
    skill_md_diff = next(
        item for item in diff.json["data"]["files"] if item["path"] == "SKILL.md"
    )
    assert skill_md_diff["status"] == "modified"
    assert "更安全" in skill_md_diff["markdown_diff"]
    assert [item["path"] for item in diff.json["data"]["files"]] == ["SKILL.md"]

    # Re-committing an unchanged draft must not create an empty version.
    noop = client.post(
        f"/skills/{skill_id}/versions", json={"commit_message": "无变化"}
    )
    assert noop.status_code == 200
    assert noop.json["data"]["id"] == second["id"]
    assert (
        db.session.query(SkillVersion).filter(SkillVersion.skill_id == skill_id).count()
        == 2
    )

    (workspace / "SKILL.md").write_text("# 外部修改\n", encoding="utf-8")
    external = client.get(f"/skills/{skill_id}").json["data"]
    assert external["working_tree_status"] == "external_modified"
    external_content = next(
        item for item in external["draft_files"] if item["path"] == "SKILL.md"
    )["content"]
    assert "外部修改" in base64.b64decode(external_content).decode()

    rollback = client.post(
        f"/skills/{skill_id}/versions/{version['id']}/rollback",
        json={"confirm_overwrite": True},
    )
    assert rollback.status_code == 200
    assert rollback.json["data"]["working_tree_status"] == "synced"
    assert "原始技能" in (workspace / "SKILL.md").read_text(encoding="utf-8")

    shutil.rmtree(workspace)
    unavailable = client.get(f"/skills/{skill_id}").json["data"]
    assert unavailable["working_tree_status"] == "unavailable"
    history_export = client.get(f"/skills/{skill_id}/versions/{version['id']}/export")
    assert history_export.status_code == 200

    exported = client.get(f"/skills/{skill_id}/versions/{version['id']}/export")
    assert exported.status_code == 200
    with zipfile.ZipFile(io.BytesIO(exported.data)) as archive:
        assert set(archive.namelist()) == {
            "SKILL.md",
            "assets/example.txt",
            "references/guide.md",
            "adapters/hyperframe.py",
            "blueprints/standard.md",
            "examples/sample.json",
            "README.md",
        }
        assert "package notes".encode() in archive.read("README.md")
    file_response = client.get(
        f"/skills/{skill_id}/files/SKILL.md", query_string={"version_id": version["id"]}
    )
    assert file_response.status_code == 200
    assert "原始技能".encode() in file_response.data
    assert db.session.query(Skill).filter(Skill.display_name == "我的技能").count() == 1
    assert (
        db.session.query(SkillVersion).filter(SkillVersion.skill_id == skill_id).count()
        == 2
    )


def test_skill_llm_scan_requires_explicit_confirmation(client):
    response = client.post(
        "/skills/00000000-0000-0000-0000-000000000000/scan/llm",
        json={"language": "zh-CN"},
    )
    assert response.status_code == 200
    assert response.json["code"] != HttpCode.SUCCESS


def test_skill_list_enforces_standard_page_size_contract(client):
    valid = client.get("/skills", query_string={"current_page": 1, "page_size": 50})
    assert valid.status_code == 200
    assert valid.json["code"] == HttpCode.SUCCESS
    assert valid.json["data"]["paginator"]["page_size"] == 50

    invalid = client.get("/skills", query_string={"current_page": 1, "page_size": 51})
    assert invalid.status_code == 200
    assert invalid.json["code"] != HttpCode.SUCCESS
    assert invalid.json["data"]["page_size"]


def test_skill_open_folder_uses_host_file_manager(client, monkeypatch):
    response = client.post(
        "/skills",
        data={"file": (io.BytesIO(b"---\nname: Open me\n---\n# Skill\n"), "SKILL.md")},
        content_type="multipart/form-data",
    )
    assert response.status_code == 200
    skill_id = response.json["data"]["id"]
    launched = []

    def fake_popen(command, **kwargs):
        launched.append((command, kwargs))

    monkeypatch.setattr("internal.service.skill_service.subprocess.Popen", fake_popen)
    opened = client.post(f"/skills/{skill_id}/open-folder")
    assert opened.status_code == 200
    assert opened.json["data"]["path"].endswith("skills/Open-me")
    assert launched
    assert launched[0][0][-1] == opened.json["data"]["path"]


def test_skill_name_is_unique_and_renaming_moves_workspace(client):
    original_name = f"可读资产-{uuid.uuid4().hex[:8]}"
    renamed_name = f"新的可读资产-{uuid.uuid4().hex[:8]}"
    response = client.post(
        "/skills",
        data={
            "file": (io.BytesIO(b"---\nname: Folder name\n---\n# Skill\n"), "SKILL.md"),
            "display_name": original_name,
        },
        content_type="multipart/form-data",
    )
    assert response.status_code == 200
    skill = response.json["data"]
    old_path = Path(skill["workspace_path"])
    assert old_path.is_dir()

    renamed = client.post(
        f"/skills/{skill['id']}", json={"display_name": renamed_name}
    )
    assert renamed.status_code == 200
    assert "workspace_path" in renamed.json["data"], renamed.json
    new_path = Path(renamed.json["data"]["workspace_path"])
    assert new_path.name == renamed_name
    assert new_path.is_dir()
    assert not old_path.exists()

    duplicate = client.post(
        "/skills",
        data={
            "file": (io.BytesIO(b"---\nname: Another\n---\n# Skill\n"), "SKILL.md"),
            "display_name": renamed_name,
        },
        content_type="multipart/form-data",
    )
    assert duplicate.status_code == 200
    assert duplicate.json["code"] != HttpCode.SUCCESS
