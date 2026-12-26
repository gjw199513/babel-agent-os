"""rename app and assistant domains to services

Revision ID: 20260708_rename_app_assistant_to_services
Revises: 20260708_agentos_monitoring_merge_heads
Create Date: 2026-07-08 18:10:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = "20260708_rename_app_assistant_to_services"
down_revision = "20260708_agentos_monitoring_merge_heads"
branch_labels = None
depends_on = None


def _inspector():
    return sa.inspect(op.get_bind())


def _tables() -> set[str]:
    return set(_inspector().get_table_names())


def _columns(table_name: str) -> set[str]:
    if table_name not in _tables():
        return set()
    return {column["name"] for column in _inspector().get_columns(table_name)}


def _rename_table(old_name: str, new_name: str) -> None:
    tables = _tables()
    if old_name in tables and new_name not in tables:
        op.rename_table(old_name, new_name)


def _rename_column(table_name: str, old_name: str, new_name: str) -> None:
    columns = _columns(table_name)
    if old_name in columns and new_name not in columns:
        with op.batch_alter_table(table_name) as batch_op:
            batch_op.alter_column(old_name, new_column_name=new_name)


def upgrade():
    _rename_table("app", "chat_service")
    _rename_table("app_config", "chat_service_config")
    _rename_table("app_config_version", "chat_service_config_version")
    _rename_table("app_dataset_join", "chat_service_dataset_join")
    _rename_table("assistant", "structured_service")
    _rename_table("assistant_execution", "structured_service_execution")
    _rename_table("app_channel_config", "chat_service_channel_config")

    _rename_column("chat_service", "app_config_id", "chat_service_config_id")
    _rename_column("chat_service", "draft_app_config_id", "draft_chat_service_config_id")

    for table in [
        "chat_service_config",
        "chat_service_config_version",
        "chat_service_dataset_join",
        "conversation",
        "message",
        "message_agent_thought",
        "workflow_result",
        "workflow_node_debug_record",
        "workflow_model_comparison",
        "workflow_run_trace",
        "end_user",
        "wechat_config",
        "wechat_end_user",
        "chat_service_channel_config",
    ]:
        _rename_column(table, "app_id", "chat_service_id")

    _rename_column("structured_service_execution", "assistant_id", "structured_service_id")


def downgrade():
    _rename_column("structured_service_execution", "structured_service_id", "assistant_id")

    for table in [
        "chat_service_channel_config",
        "wechat_end_user",
        "wechat_config",
        "end_user",
        "workflow_run_trace",
        "workflow_model_comparison",
        "workflow_node_debug_record",
        "workflow_result",
        "message_agent_thought",
        "message",
        "conversation",
        "chat_service_dataset_join",
        "chat_service_config_version",
        "chat_service_config",
    ]:
        _rename_column(table, "chat_service_id", "app_id")

    _rename_column("chat_service", "draft_chat_service_config_id", "draft_app_config_id")
    _rename_column("chat_service", "chat_service_config_id", "app_config_id")

    _rename_table("chat_service_channel_config", "app_channel_config")
    _rename_table("structured_service_execution", "assistant_execution")
    _rename_table("structured_service", "assistant")
    _rename_table("chat_service_dataset_join", "app_dataset_join")
    _rename_table("chat_service_config_version", "app_config_version")
    _rename_table("chat_service_config", "app_config")
    _rename_table("chat_service", "app")
