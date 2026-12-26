"""add generic user configuration and account-scoped file artifacts

Revision ID: 20260712_user_scoped_files_and_config
Revises: 20260710_spec_to_graph_task
Create Date: 2026-07-12 19:00:00.000000
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "20260712_user_scoped_files_and_config"
down_revision = "20260710_spec_to_graph_task"
branch_labels = None
depends_on = None


def _is_postgresql() -> bool:
    return op.get_bind().dialect.name == "postgresql"


def _json_type():
    return postgresql.JSONB(astext_type=sa.Text()) if _is_postgresql() else sa.JSON()


def _json_default(value: str) -> sa.TextClause:
    return sa.text(f"'{value}'::jsonb") if _is_postgresql() else sa.text(f"'{value}'")


def _table_exists(name: str) -> bool:
    return name in sa.inspect(op.get_bind()).get_table_names()


def _column_names(name: str) -> set[str]:
    return {column["name"] for column in sa.inspect(op.get_bind()).get_columns(name)}


def upgrade():
    if _table_exists("configuration_template"):
        if not _table_exists("system_configuration_value"):
            _create_system_configuration_table()
        return

    op.create_table(
        "configuration_template",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("namespace", sa.String(length=100), server_default="", nullable=False),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("display_name", sa.String(length=255), server_default="", nullable=False),
        sa.Column("description", sa.Text(), server_default="", nullable=False),
        sa.Column("documentation_url", sa.String(length=1024), server_default="", nullable=False),
        sa.Column("owner_type", sa.String(length=50), server_default="builtin_tool", nullable=False),
        sa.Column("owner_key", sa.String(length=255), server_default="", nullable=False),
        sa.Column("status", sa.String(length=50), server_default="active", nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_configuration_template_id"),
        sa.UniqueConstraint("namespace", "version", name="uq_configuration_template_namespace_version"),
    )
    op.create_index("configuration_template_namespace_idx", "configuration_template", ["namespace"])

    op.create_table(
        "configuration_field_definition",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("template_id", sa.UUID(), nullable=False),
        sa.Column("field_key", sa.String(length=100), server_default="", nullable=False),
        sa.Column("display_name", sa.String(length=255), server_default="", nullable=False),
        sa.Column("description", sa.Text(), server_default="", nullable=False),
        sa.Column("value_type", sa.String(length=50), server_default="string", nullable=False),
        sa.Column("input_type", sa.String(length=50), server_default="text", nullable=False),
        sa.Column("required", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("sensitive", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("default_value", _json_type(), server_default=_json_default("{}"), nullable=False),
        sa.Column("validation", _json_type(), server_default=_json_default("{}"), nullable=False),
        sa.Column("placeholder", sa.String(length=1024), server_default="", nullable=False),
        sa.Column("sort_order", sa.Integer(), server_default="0", nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_configuration_field_definition_id"),
        sa.UniqueConstraint("template_id", "field_key", name="uq_configuration_field_definition_template_key"),
    )
    op.create_index("configuration_field_definition_template_id_idx", "configuration_field_definition", ["template_id"])

    op.create_table(
        "user_configuration_profile",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("account_id", sa.UUID(), nullable=False),
        sa.Column("template_id", sa.UUID(), nullable=False),
        sa.Column("template_version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("display_name", sa.String(length=255), server_default="", nullable=False),
        sa.Column("enabled", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("metadata", _json_type(), server_default=_json_default("{}"), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_user_configuration_profile_id"),
        sa.UniqueConstraint("account_id", "template_id", "display_name", name="uq_user_configuration_profile_name"),
    )
    op.create_index("user_configuration_profile_account_id_idx", "user_configuration_profile", ["account_id"])
    op.create_index("user_configuration_profile_template_id_idx", "user_configuration_profile", ["template_id"])

    op.create_table(
        "user_configuration_value",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("account_id", sa.UUID(), nullable=False),
        sa.Column("profile_id", sa.UUID(), nullable=False),
        sa.Column("field_key", sa.String(length=100), server_default="", nullable=False),
        sa.Column("value", _json_type(), server_default=_json_default("{}"), nullable=False),
        sa.Column("encrypted_value", sa.Text(), server_default="", nullable=False),
        sa.Column("sensitive", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_user_configuration_value_id"),
        sa.UniqueConstraint("profile_id", "field_key", name="uq_user_configuration_value_profile_key"),
    )
    op.create_index("user_configuration_value_account_id_idx", "user_configuration_value", ["account_id"])
    op.create_index("user_configuration_value_profile_id_idx", "user_configuration_value", ["profile_id"])

    op.create_table(
        "file_artifact",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("account_id", sa.UUID(), nullable=False),
        sa.Column("storage_key", sa.String(length=1024), server_default="", nullable=False),
        sa.Column("name", sa.String(length=255), server_default="", nullable=False),
        sa.Column("mime_type", sa.String(length=255), server_default="application/octet-stream", nullable=False),
        sa.Column("size", sa.Integer(), server_default="0", nullable=False),
        sa.Column("source_type", sa.String(length=100), server_default="local_file", nullable=False),
        sa.Column("source_id", sa.UUID(), nullable=True),
        sa.Column("metadata", _json_type(), server_default=_json_default("{}"), nullable=False),
        sa.Column("status", sa.String(length=50), server_default="active", nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_file_artifact_id"),
        sa.UniqueConstraint("storage_key", name="uq_file_artifact_storage_key"),
    )
    op.create_index("file_artifact_account_id_idx", "file_artifact", ["account_id"])
    op.create_index("file_artifact_source_idx", "file_artifact", ["source_type", "source_id"])
    _create_system_configuration_table()


def _create_system_configuration_table() -> None:
    op.create_table(
        "system_configuration_value",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("namespace", sa.String(length=100), server_default="", nullable=False),
        sa.Column("config_key", sa.String(length=100), server_default="", nullable=False),
        sa.Column("value", _json_type(), server_default=_json_default("{}"), nullable=False),
        sa.Column("visibility", sa.String(length=50), server_default="hidden", nullable=False),
        sa.Column("editable_scope", sa.String(length=50), server_default="system", nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_system_configuration_value_id"),
        sa.UniqueConstraint("namespace", "config_key", name="uq_system_configuration_value_namespace_key"),
    )
    op.create_index("system_configuration_value_namespace_idx", "system_configuration_value", ["namespace"])


def downgrade():
    op.drop_index("system_configuration_value_namespace_idx", table_name="system_configuration_value")
    op.drop_table("system_configuration_value")
    op.drop_index("file_artifact_source_idx", table_name="file_artifact")
    op.drop_index("file_artifact_account_id_idx", table_name="file_artifact")
    op.drop_table("file_artifact")
    op.drop_index("user_configuration_value_profile_id_idx", table_name="user_configuration_value")
    op.drop_index("user_configuration_value_account_id_idx", table_name="user_configuration_value")
    op.drop_table("user_configuration_value")
    op.drop_index("user_configuration_profile_template_id_idx", table_name="user_configuration_profile")
    op.drop_index("user_configuration_profile_account_id_idx", table_name="user_configuration_profile")
    op.drop_table("user_configuration_profile")
    op.drop_index("configuration_field_definition_template_id_idx", table_name="configuration_field_definition")
    op.drop_table("configuration_field_definition")
    op.drop_index("configuration_template_namespace_idx", table_name="configuration_template")
    op.drop_table("configuration_template")
