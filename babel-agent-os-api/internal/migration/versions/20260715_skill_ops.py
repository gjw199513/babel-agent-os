"""add SkillOps asset and immutable version snapshots

Revision ID: 20260715_skill_ops
Revises: 20260712_user_scoped_files_and_config
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "20260715_skill_ops"
down_revision = "20260712_user_scoped_files_and_config"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "skill",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("account_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("display_name", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("original_name", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("draft_files", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("default_version_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("status", sa.String(length=50), nullable=False, server_default="draft"),
        sa.Column("skill_md_hash", sa.String(length=128), nullable=False, server_default=""),
        sa.Column("package_hash", sa.String(length=128), nullable=False, server_default=""),
        sa.Column("static_scan_status", sa.String(length=50), nullable=False, server_default="pending"),
        sa.Column("static_scan_report", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("llm_scan_status", sa.String(length=50), nullable=False, server_default="not_run"),
        sa.Column("llm_scan_report", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("llm_report_language", sa.String(length=32), nullable=True),
        sa.Column("llm_report_package_hash", sa.String(length=128), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_skill_id"),
    )
    op.create_index("skill_account_id_idx", "skill", ["account_id"])
    op.create_index("skill_status_idx", "skill", ["status"])
    op.create_table(
        "skill_version",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("skill_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("account_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("files", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("manifest", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("skill_md_hash", sa.String(length=128), nullable=False, server_default=""),
        sa.Column("package_hash", sa.String(length=128), nullable=False, server_default=""),
        sa.Column("commit_message", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("static_scan_report", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("llm_scan_report", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("llm_report_language", sa.String(length=32), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_skill_version_id"),
    )
    op.create_index("skill_version_skill_id_idx", "skill_version", ["skill_id"])
    op.create_index("skill_version_account_id_idx", "skill_version", ["account_id"])


def downgrade():
    op.drop_index("skill_version_account_id_idx", table_name="skill_version")
    op.drop_index("skill_version_skill_id_idx", table_name="skill_version")
    op.drop_table("skill_version")
    op.drop_index("skill_status_idx", table_name="skill")
    op.drop_index("skill_account_id_idx", table_name="skill")
    op.drop_table("skill")
