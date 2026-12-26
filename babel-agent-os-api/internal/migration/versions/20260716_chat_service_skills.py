"""add chat service skill bindings and reference mode

Revision ID: 20260716_chat_service_skills
Revises: 20260716_skill_local_workspace, 20260716_user_data_assets
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "20260716_chat_service_skills"
down_revision = ("20260716_skill_local_workspace", "20260716_user_data_assets")
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("chat_service_config", sa.Column("skill_reference_mode", sa.String(length=16), nullable=False, server_default="auto"))
    op.add_column("chat_service_config", sa.Column("skill_references", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="[]"))
    op.add_column("chat_service_config_version", sa.Column("skill_reference_mode", sa.String(length=16), nullable=False, server_default="auto"))
    op.add_column("chat_service_config_version", sa.Column("skill_references", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="[]"))
    op.create_table(
        "chat_service_skill",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("chat_service_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_type", sa.String(length=16), nullable=False, server_default="local"),
        sa.Column("source_asset_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("source_asset_name", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("original_name", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("display_name", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("storage_prefix", sa.String(length=512), nullable=False, server_default=""),
        sa.Column("source_package_hash", sa.String(length=128), nullable=False, server_default=""),
        sa.Column("local_package_hash", sa.String(length=128), nullable=False, server_default=""),
        sa.Column("source_status", sa.String(length=32), nullable=False, server_default="local_only"),
        sa.Column("enabled", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("static_scan_report", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_chat_service_skill_id"),
    )
    op.create_index("chat_service_skill_chat_service_id_idx", "chat_service_skill", ["chat_service_id"])
    op.create_index("chat_service_skill_source_asset_id_idx", "chat_service_skill", ["source_asset_id"])


def downgrade():
    op.drop_index("chat_service_skill_source_asset_id_idx", table_name="chat_service_skill")
    op.drop_index("chat_service_skill_chat_service_id_idx", table_name="chat_service_skill")
    op.drop_table("chat_service_skill")
    op.drop_column("chat_service_config_version", "skill_references")
    op.drop_column("chat_service_config_version", "skill_reference_mode")
    op.drop_column("chat_service_config", "skill_references")
    op.drop_column("chat_service_config", "skill_reference_mode")
