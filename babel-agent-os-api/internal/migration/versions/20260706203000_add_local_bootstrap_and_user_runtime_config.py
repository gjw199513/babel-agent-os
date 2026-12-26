"""add local bootstrap and user runtime config

Revision ID: 20260706203000
Revises: 20260704191600
Create Date: 2026-07-06 20:30:00.000000

"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = "20260706203000"
down_revision = "20260704191600"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "local_bootstrap_state",
        sa.Column("id", sa.UUID(), server_default=sa.text("uuid_generate_v4()"), nullable=False),
        sa.Column("key", sa.String(length=255), server_default=sa.text("''::character varying"), nullable=False),
        sa.Column("value", sa.String(length=255), server_default=sa.text("''::character varying"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP(0)"), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP(0)"), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_local_bootstrap_state_id"),
    )
    with op.batch_alter_table("local_bootstrap_state", schema=None) as batch_op:
        batch_op.create_index("local_bootstrap_state_key_idx", ["key"], unique=True)

    op.create_table(
        "user_runtime_config",
        sa.Column("id", sa.UUID(), server_default=sa.text("uuid_generate_v4()"), nullable=False),
        sa.Column("account_id", sa.UUID(), nullable=False),
        sa.Column("config_type", sa.String(length=64), server_default=sa.text("''::character varying"), nullable=False),
        sa.Column("display_name", sa.String(length=255), server_default=sa.text("''::character varying"), nullable=False),
        sa.Column("url", sa.String(length=1024), server_default=sa.text("''::character varying"), nullable=False),
        sa.Column("api_key", sa.Text(), server_default=sa.text("''::text"), nullable=False),
        sa.Column("model_name", sa.String(length=255), server_default=sa.text("''::character varying"), nullable=False),
        sa.Column("extra", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP(0)"), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP(0)"), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_user_runtime_config_id"),
    )
    with op.batch_alter_table("user_runtime_config", schema=None) as batch_op:
        batch_op.create_index("user_runtime_config_account_type_idx", ["account_id", "config_type"], unique=False)
        batch_op.create_index("user_runtime_config_account_name_idx", ["account_id", "display_name"], unique=False)


def downgrade():
    with op.batch_alter_table("user_runtime_config", schema=None) as batch_op:
        batch_op.drop_index("user_runtime_config_account_name_idx")
        batch_op.drop_index("user_runtime_config_account_type_idx")
    op.drop_table("user_runtime_config")

    with op.batch_alter_table("local_bootstrap_state", schema=None) as batch_op:
        batch_op.drop_index("local_bootstrap_state_key_idx")
    op.drop_table("local_bootstrap_state")
