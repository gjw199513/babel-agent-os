"""allow one workbench tool category to contain API and MCP assets"""
from alembic import op
import sqlalchemy as sa


revision = "20260717_tool_category_refs"
down_revision = "20260717_workbench"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "workbench_category_asset",
        sa.Column("asset_type", sa.String(length=64), nullable=True),
    )
    op.execute(
        """
        UPDATE workbench_category_asset AS category_asset
        SET asset_type = category.asset_type
        FROM workbench_category AS category
        WHERE category.id = category_asset.category_id
        """
    )
    op.alter_column("workbench_category_asset", "asset_type", nullable=False)
    op.drop_constraint(
        "uq_workbench_category_asset_ref",
        "workbench_category_asset",
        type_="unique",
    )
    op.create_unique_constraint(
        "uq_workbench_category_asset_ref",
        "workbench_category_asset",
        ["category_id", "asset_type", "asset_id"],
    )
    op.create_index(
        "workbench_category_asset_type_idx",
        "workbench_category_asset",
        ["asset_type", "asset_id"],
    )


def downgrade():
    op.drop_index("workbench_category_asset_type_idx", table_name="workbench_category_asset")
    op.drop_constraint(
        "uq_workbench_category_asset_ref",
        "workbench_category_asset",
        type_="unique",
    )
    op.create_unique_constraint(
        "uq_workbench_category_asset_ref",
        "workbench_category_asset",
        ["category_id", "asset_id"],
    )
    op.drop_column("workbench_category_asset", "asset_type")
