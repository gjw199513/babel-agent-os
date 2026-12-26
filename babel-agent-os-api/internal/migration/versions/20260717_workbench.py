"""add account workbench projects, favorites and typed categories"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "20260717_workbench"
down_revision = "20260716_agent_memory_files"
branch_labels = None
depends_on = None


def _uuid(name, nullable=False):
    return sa.Column(name, postgresql.UUID(as_uuid=True), nullable=nullable)


def upgrade():
    op.create_table(
        "workbench_project",
        _uuid("id"),
        sa.Column("owner_type", sa.String(length=32), nullable=False, server_default="account"),
        _uuid("owner_id"),
        sa.Column("name", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="active"),
        sa.Column("icon", sa.String(length=255), nullable=False, server_default="icon-folder"),
        sa.Column("color", sa.String(length=32), nullable=False, server_default="#4F46E5"),
        _uuid("cover_file_id", nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_workbench_project_id"),
    )
    op.create_index("workbench_project_owner_idx", "workbench_project", ["owner_type", "owner_id"])
    op.create_index("workbench_project_updated_at_idx", "workbench_project", ["updated_at"])

    op.create_table(
        "workbench_project_asset",
        _uuid("id"),
        _uuid("project_id"),
        sa.Column("asset_type", sa.String(length=64), nullable=False),
        _uuid("asset_id"),
        sa.Column("role", sa.String(length=32), nullable=False, server_default="reference"),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_workbench_project_asset_id"),
        sa.UniqueConstraint("project_id", "asset_type", "asset_id", name="uq_workbench_project_asset_ref"),
    )
    op.create_index("workbench_project_asset_project_idx", "workbench_project_asset", ["project_id"])
    op.create_index("workbench_project_asset_ref_idx", "workbench_project_asset", ["asset_type", "asset_id"])

    op.create_table(
        "workbench_favorite",
        _uuid("id"),
        sa.Column("owner_type", sa.String(length=32), nullable=False, server_default="account"),
        _uuid("owner_id"),
        sa.Column("asset_type", sa.String(length=64), nullable=False),
        _uuid("asset_id"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_workbench_favorite_id"),
        sa.UniqueConstraint("owner_type", "owner_id", "asset_type", "asset_id", name="uq_workbench_favorite_ref"),
    )
    op.create_index("workbench_favorite_owner_idx", "workbench_favorite", ["owner_type", "owner_id"])

    op.create_table(
        "workbench_category",
        _uuid("id"),
        sa.Column("owner_type", sa.String(length=32), nullable=False, server_default="account"),
        _uuid("owner_id"),
        sa.Column("asset_type", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False, server_default=""),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_workbench_category_id"),
        sa.UniqueConstraint("owner_type", "owner_id", "asset_type", "name", name="uq_workbench_category_owner_type_name"),
    )
    op.create_index("workbench_category_owner_type_idx", "workbench_category", ["owner_type", "owner_id", "asset_type"])

    op.create_table(
        "workbench_category_asset",
        _uuid("id"),
        _uuid("category_id"),
        _uuid("asset_id"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_workbench_category_asset_id"),
        sa.UniqueConstraint("category_id", "asset_id", name="uq_workbench_category_asset_ref"),
    )
    op.create_index("workbench_category_asset_category_idx", "workbench_category_asset", ["category_id"])
    op.create_index("workbench_category_asset_asset_idx", "workbench_category_asset", ["asset_id"])


def downgrade():
    op.drop_index("workbench_category_asset_asset_idx", table_name="workbench_category_asset")
    op.drop_index("workbench_category_asset_category_idx", table_name="workbench_category_asset")
    op.drop_table("workbench_category_asset")
    op.drop_index("workbench_category_owner_type_idx", table_name="workbench_category")
    op.drop_table("workbench_category")
    op.drop_index("workbench_favorite_owner_idx", table_name="workbench_favorite")
    op.drop_table("workbench_favorite")
    op.drop_index("workbench_project_asset_ref_idx", table_name="workbench_project_asset")
    op.drop_index("workbench_project_asset_project_idx", table_name="workbench_project_asset")
    op.drop_table("workbench_project_asset")
    op.drop_index("workbench_project_updated_at_idx", table_name="workbench_project")
    op.drop_index("workbench_project_owner_idx", table_name="workbench_project")
    op.drop_table("workbench_project")
