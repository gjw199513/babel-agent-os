"""add mcp tools

Revision ID: 20260704191600
Revises: 8f228556760d
Create Date: 2026-07-04 19:16:00.000000

"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = "20260704191600"
down_revision = "8f228556760d"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "mcp_tool_provider",
        sa.Column("id", sa.UUID(), server_default=sa.text("uuid_generate_v4()"), nullable=False),
        sa.Column("account_id", sa.UUID(), nullable=False),
        sa.Column("name", sa.String(length=255), server_default=sa.text("''::character varying"), nullable=False),
        sa.Column("description", sa.Text(), server_default=sa.text("''::text"), nullable=False),
        sa.Column("transport", sa.String(length=255), server_default=sa.text("'http'::character varying"), nullable=False),
        sa.Column("url", sa.String(length=1024), server_default=sa.text("''::character varying"), nullable=False),
        sa.Column("headers", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("config", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("mcp_schema", sa.Text(), server_default=sa.text("''::text"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP(0)"), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP(0)"), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_mcp_tool_provider_id"),
    )
    with op.batch_alter_table("mcp_tool_provider", schema=None) as batch_op:
        batch_op.create_index("mcp_tool_provider_account_id_idx", ["account_id"], unique=False)
        batch_op.create_index("mcp_tool_provider_name_idx", ["name"], unique=False)

    op.create_table(
        "mcp_tool",
        sa.Column("id", sa.UUID(), server_default=sa.text("uuid_generate_v4()"), nullable=False),
        sa.Column("account_id", sa.UUID(), nullable=False),
        sa.Column("provider_id", sa.UUID(), nullable=False),
        sa.Column("name", sa.String(length=255), server_default=sa.text("''::character varying"), nullable=False),
        sa.Column("description", sa.Text(), server_default=sa.text("''::text"), nullable=False),
        sa.Column("input_schema", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("tool_metadata", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP(0)"), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP(0)"), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_mcp_tool_id"),
    )
    with op.batch_alter_table("mcp_tool", schema=None) as batch_op:
        batch_op.create_index("mcp_tool_account_id_idx", ["account_id"], unique=False)
        batch_op.create_index("mcp_tool_provider_id_name_idx", ["provider_id", "name"], unique=False)


def downgrade():
    with op.batch_alter_table("mcp_tool", schema=None) as batch_op:
        batch_op.drop_index("mcp_tool_provider_id_name_idx")
        batch_op.drop_index("mcp_tool_account_id_idx")
    op.drop_table("mcp_tool")

    with op.batch_alter_table("mcp_tool_provider", schema=None) as batch_op:
        batch_op.drop_index("mcp_tool_provider_name_idx")
        batch_op.drop_index("mcp_tool_provider_account_id_idx")
    op.drop_table("mcp_tool_provider")
