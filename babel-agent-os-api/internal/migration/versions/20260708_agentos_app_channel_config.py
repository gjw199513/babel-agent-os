"""add agentos app channel config

Revision ID: 20260708_agentos_chat_service_channel_config
Revises: 20260708_agentos_model_comparison
Create Date: 2026-07-08 17:20:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "20260708_agentos_chat_service_channel_config"
down_revision = "20260708_agentos_model_comparison"
branch_labels = None
depends_on = None


def _is_postgresql() -> bool:
    return op.get_bind().dialect.name == "postgresql"


def _uuid_column(name: str, nullable: bool = False) -> sa.Column:
    server_default = sa.text("uuid_generate_v4()") if _is_postgresql() and name == "id" else None
    return sa.Column(name, sa.UUID(), server_default=server_default, nullable=nullable)


def _string_default(value: str) -> sa.TextClause:
    if _is_postgresql():
        return sa.text(f"'{value}'::character varying")
    return sa.text(f"'{value}'")


def _json_type():
    if _is_postgresql():
        return postgresql.JSONB(astext_type=sa.Text())
    return sa.JSON()


def _json_default(value: str) -> sa.TextClause:
    if _is_postgresql():
        return sa.text(f"'{value}'::jsonb")
    return sa.text(f"'{value}'")


def upgrade():
    op.create_table(
        "chat_service_channel_config",
        _uuid_column("id"),
        _uuid_column("chat_service_id"),
        sa.Column("channel_key", sa.String(length=100), server_default=_string_default(""), nullable=False),
        _uuid_column("account_id"),
        sa.Column("config", _json_type(), server_default=_json_default("{}"), nullable=False),
        sa.Column("status", sa.String(length=50), server_default=_string_default(""), nullable=False),
        sa.Column("enabled", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("capabilities", _json_type(), server_default=_json_default("[]"), nullable=False),
        sa.Column("last_error", sa.String(length=1024), server_default=_string_default(""), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_chat_service_channel_config_id"),
    )
    op.create_index("chat_service_channel_config_app_channel_idx", "chat_service_channel_config", ["chat_service_id", "channel_key"])
    op.create_index("chat_service_channel_config_chat_service_id_idx", "chat_service_channel_config", ["chat_service_id"])


def downgrade():
    op.drop_index("chat_service_channel_config_chat_service_id_idx", table_name="chat_service_channel_config")
    op.drop_index("chat_service_channel_config_app_channel_idx", table_name="chat_service_channel_config")
    op.drop_table("chat_service_channel_config")
