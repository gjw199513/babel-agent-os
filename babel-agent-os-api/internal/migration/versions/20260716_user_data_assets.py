"""add user-scoped data asset metadata and audit tables"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "20260716_user_data_assets"
down_revision = "20260715_dataset_embedding_fingerprint"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "user_data_asset",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("account_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("physical_table_name", sa.String(length=255), nullable=False),
        sa.Column("schema", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="active"),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_user_data_asset_id"),
        sa.UniqueConstraint("physical_table_name"),
        sa.UniqueConstraint("account_id", "name", name="uq_user_data_asset_account_name"),
    )
    op.create_index("user_data_asset_account_id_idx", "user_data_asset", ["account_id"])
    op.create_table(
        "user_data_asset_audit",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("asset_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("account_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("row_id", sa.String(length=64), nullable=True),
        sa.Column("action", sa.String(length=32), nullable=False, server_default=""),
        sa.Column("source", sa.String(length=32), nullable=False, server_default="management"),
        sa.Column("source_workflow_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("source_run_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("before_data", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("after_data", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_user_data_asset_audit_id"),
    )
    op.create_index("user_data_asset_audit_asset_id_idx", "user_data_asset_audit", ["asset_id"])
    op.create_index("user_data_asset_audit_account_id_idx", "user_data_asset_audit", ["account_id"])


def downgrade():
    op.drop_index("user_data_asset_audit_account_id_idx", table_name="user_data_asset_audit")
    op.drop_index("user_data_asset_audit_asset_id_idx", table_name="user_data_asset_audit")
    op.drop_table("user_data_asset_audit")
    op.drop_index("user_data_asset_account_id_idx", table_name="user_data_asset")
    op.drop_table("user_data_asset")
