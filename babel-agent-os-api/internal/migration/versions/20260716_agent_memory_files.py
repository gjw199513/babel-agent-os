"""add per-chat-service AGENTS.md/MEMORY.md metadata"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "20260716_agent_memory_files"
down_revision = "20260716_chat_service_skills"
branch_labels = None
depends_on = None


def _json_type():
    return postgresql.JSONB(astext_type=sa.Text()) if op.get_bind().dialect.name == "postgresql" else sa.JSON()


def _json_default():
    return sa.text("'[]'::jsonb") if op.get_bind().dialect.name == "postgresql" else sa.text("'[]'")


def upgrade():
    for table in ("chat_service_config", "chat_service_config_version"):
        inspector = sa.inspect(op.get_bind())
        columns = {column["name"] for column in inspector.get_columns(table)}
        if "agents_hash" not in columns:
            op.add_column(table, sa.Column("agents_hash", sa.String(length=128), nullable=False, server_default=""))
    op.create_table(
        "chat_service_memory_metadata",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("chat_service_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("content_hash", sa.String(length=128), nullable=False, server_default=""),
        sa.Column("version", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("source", sa.String(length=32), nullable=False, server_default="system"),
        sa.Column("last_operations", _json_type(), nullable=False, server_default=_json_default()),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_chat_service_memory_metadata_id"),
        sa.UniqueConstraint("chat_service_id", name="uq_chat_service_memory_metadata_chat_service_id"),
    )


def downgrade():
    op.drop_table("chat_service_memory_metadata")
    op.drop_column("chat_service_config_version", "agents_hash")
    op.drop_column("chat_service_config", "agents_hash")
