"""merge API and MCP provider/tool records into one registry"""

import copy
from typing import Any

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


revision = "20260717_unified_protocol_tools"
down_revision = "20260717_tool_category_refs"
branch_labels = None
depends_on = None


def _uuid_column(name: str, *, nullable: bool = False) -> sa.Column:
    return sa.Column(name, postgresql.UUID(as_uuid=True), nullable=nullable)


def _json_type():
    return postgresql.JSONB(astext_type=sa.Text())


def _json_default(value: str):
    return sa.text(f"'{value}'::jsonb")


def _create_tables():
    op.create_table(
        "tool_provider",
        _uuid_column("id"),
        _uuid_column("account_id"),
        sa.Column("source_type", sa.String(length=64), nullable=False, server_default="api"),
        sa.Column("name", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="active"),
        sa.Column("icon", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("transport", sa.String(length=255), nullable=False, server_default="http"),
        sa.Column("url", sa.String(length=1024), nullable=False, server_default=""),
        sa.Column("headers", _json_type(), nullable=False, server_default=_json_default("{}")),
        sa.Column("config", _json_type(), nullable=False, server_default=_json_default("{}")),
        sa.Column("openapi_schema", sa.Text(), nullable=False, server_default=""),
        sa.Column("mcp_schema", sa.Text(), nullable=False, server_default=""),
        sa.Column("overrides", _json_type(), nullable=False, server_default=_json_default("{}")),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_tool_provider_id"),
    )
    op.create_index("tool_provider_account_source_idx", "tool_provider", ["account_id", "source_type"])
    op.create_index("tool_provider_name_idx", "tool_provider", ["name"])

    op.create_table(
        "tool",
        _uuid_column("id"),
        _uuid_column("account_id"),
        _uuid_column("provider_id"),
        sa.Column("source_type", sa.String(length=64), nullable=False, server_default="api"),
        sa.Column("tool_key", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("name", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="active"),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("url", sa.String(length=1024), nullable=False, server_default=""),
        sa.Column("method", sa.String(length=32), nullable=False, server_default=""),
        sa.Column("parameters", _json_type(), nullable=False, server_default=_json_default("[]")),
        sa.Column("input_schema", _json_type(), nullable=False, server_default=_json_default("{}")),
        sa.Column("tool_metadata", _json_type(), nullable=False, server_default=_json_default("{}")),
        sa.Column("overrides", _json_type(), nullable=False, server_default=_json_default("{}")),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_tool_id"),
        sa.UniqueConstraint("provider_id", "tool_key", name="uq_tool_provider_key"),
    )
    op.create_index("tool_account_source_idx", "tool", ["account_id", "source_type"])
    op.create_index("tool_provider_key_idx", "tool", ["provider_id", "tool_key"])
    op.create_index("tool_name_idx", "tool", ["name"])


def _copy_records(connection):
    connection.execute(sa.text(
        "CREATE TEMP TABLE tool_provider_id_map (source_type varchar(64), old_id uuid, new_id uuid) ON COMMIT DROP"
    ))
    connection.execute(sa.text(
        "CREATE TEMP TABLE tool_id_map (source_type varchar(64), old_id uuid, old_provider_id uuid, old_key varchar(255), new_id uuid) ON COMMIT DROP"
    ))

    connection.execute(sa.text(
        """
        INSERT INTO tool_provider_id_map(source_type, old_id, new_id)
        SELECT 'api', id, uuid_generate_v4() FROM api_tool_provider
        UNION ALL
        SELECT 'mcp', id, uuid_generate_v4() FROM mcp_tool_provider
        """
    ))
    connection.execute(sa.text(
        """
        INSERT INTO tool_provider(
            id, account_id, source_type, name, description, status, icon, transport, url,
            headers, config, openapi_schema, mcp_schema, overrides, updated_at, created_at
        )
        SELECT map.new_id, old.account_id, 'api', old.name, old.description, 'active', old.icon,
               'http', '', old.headers, '{}'::jsonb, old.openapi_schema, '', '{}'::jsonb,
               old.updated_at, old.created_at
        FROM api_tool_provider old
        JOIN tool_provider_id_map map ON map.source_type = 'api' AND map.old_id = old.id
        UNION ALL
        SELECT map.new_id, old.account_id, 'mcp', old.name, old.description, 'active', '', old.transport,
               old.url, old.headers, old.config, '', old.mcp_schema, '{}'::jsonb,
               old.updated_at, old.created_at
        FROM mcp_tool_provider old
        JOIN tool_provider_id_map map ON map.source_type = 'mcp' AND map.old_id = old.id
        """
    ))
    connection.execute(sa.text(
        """
        INSERT INTO tool_id_map(source_type, old_id, old_provider_id, old_key, new_id)
        SELECT 'api', old.id, old.provider_id, old.name, uuid_generate_v4() FROM api_tool old
        UNION ALL
        SELECT 'mcp', old.id, old.provider_id, old.name, uuid_generate_v4() FROM mcp_tool old
        """
    ))
    connection.execute(sa.text(
        """
        INSERT INTO tool(
            id, account_id, provider_id, source_type, tool_key, name, description, status, enabled,
            url, method, parameters, input_schema, tool_metadata, overrides, updated_at, created_at
        )
        SELECT map.new_id, old.account_id, provider_map.new_id, 'api', old.name, old.name,
               old.description, 'active', true, old.url, old.method, old.parameters,
               '{}', '{}', '{}', old.updated_at, old.created_at
        FROM api_tool old
        JOIN tool_id_map map ON map.source_type = 'api' AND map.old_id = old.id
        JOIN tool_provider_id_map provider_map ON provider_map.source_type = 'api'
            AND provider_map.old_id = old.provider_id
        UNION ALL
        SELECT map.new_id, old.account_id, provider_map.new_id, 'mcp', old.name, old.name,
               old.description, 'active', true, '', '', '[]', old.input_schema,
               old.tool_metadata, '{}', old.updated_at, old.created_at
        FROM mcp_tool old
        JOIN tool_id_map map ON map.source_type = 'mcp' AND map.old_id = old.id
        JOIN tool_provider_id_map provider_map ON provider_map.source_type = 'mcp'
            AND provider_map.old_id = old.provider_id
        """
    ))

    provider_rows = connection.execute(sa.text(
        "SELECT source_type, old_id::text, new_id::text FROM tool_provider_id_map"
    )).all()
    tool_rows = connection.execute(sa.text(
        "SELECT source_type, old_id::text, old_provider_id::text, old_key, new_id::text FROM tool_id_map"
    )).all()
    provider_map = {(row[0], row[1]): row[2] for row in provider_rows}
    tool_map = {}
    for source_type, old_id, old_provider_id, old_key, new_id in tool_rows:
        tool_map[(source_type, old_provider_id, old_id)] = new_id
        tool_map[(source_type, old_provider_id, old_key)] = new_id
    return provider_map, tool_map


def _rewrite_tool_refs(value: Any, provider_map: dict, tool_map: dict) -> Any:
    if isinstance(value, list):
        return [_rewrite_tool_refs(item, provider_map, tool_map) for item in value]
    if not isinstance(value, dict):
        return value

    result = copy.deepcopy(value)
    source_type = result.get("type")
    if source_type in {"api_tool", "mcp_tool"}:
        protocol = "api" if source_type == "api_tool" else "mcp"
        old_provider_id = str(result.get("provider_id") or "")
        old_tool_id = str(result.get("tool_id") or "")
        new_provider_id = provider_map.get((protocol, old_provider_id))
        new_tool_id = tool_map.get((protocol, old_provider_id, old_tool_id))
        if new_provider_id and new_tool_id:
            result["type"] = "provider_tool"
            result["provider_id"] = new_provider_id
            result["tool_id"] = new_tool_id

    return {key: _rewrite_tool_refs(item, provider_map, tool_map) for key, item in result.items()}


def _rewrite_json_columns(connection, provider_map: dict, tool_map: dict):
    metadata = sa.MetaData()
    targets = {
        "chat_service_config": ("tools",),
        "chat_service_config_version": ("tools",),
        "workflow": ("graph", "draft_graph"),
        "multi_agent_orchestration": ("graph", "draft_graph"),
        "workflow_graph_version": ("graph",),
        "workflow_result": ("graph",),
        "solution_asset": ("draft_graph",),
    }
    inspector = sa.inspect(connection)
    for table_name, columns in targets.items():
        if not inspector.has_table(table_name):
            continue
        table = sa.Table(table_name, metadata, autoload_with=connection)
        primary_key = list(table.primary_key.columns)[0]
        for row in connection.execute(sa.select(table)).mappings().all():
            updates = {}
            for column in columns:
                if column in table.c and row[column] is not None:
                    rewritten = _rewrite_tool_refs(row[column], provider_map, tool_map)
                    if rewritten != row[column]:
                        updates[column] = rewritten
            if updates:
                connection.execute(table.update().where(primary_key == row[primary_key]).values(**updates))


def _rewrite_workbench_refs(connection, provider_map):
    inspector = sa.inspect(connection)
    for table_name in ("workbench_project_asset", "workbench_favorite", "workbench_category_asset"):
        if not inspector.has_table(table_name):
            continue
        table = sa.Table(table_name, sa.MetaData(), autoload_with=connection)
        rows = connection.execute(sa.select(table)).mappings().all()
        for row in rows:
            asset_type = row.get("asset_type")
            if asset_type not in {"api_tool", "mcp_tool"}:
                continue
            protocol = "api" if asset_type == "api_tool" else "mcp"
            new_id = provider_map.get((protocol, str(row["asset_id"])))
            if not new_id:
                continue
            values = {"asset_type": "tool_provider", "asset_id": new_id}
            where = table.c.id == row["id"]
            connection.execute(table.update().where(where).values(**values))

    if inspector.has_table("workbench_category"):
        connection.execute(sa.text(
            "UPDATE workbench_category SET asset_type='tool_provider' WHERE asset_type IN ('api_tool', 'mcp_tool')"
        ))


def upgrade():
    _create_tables()
    connection = op.get_bind()
    provider_map, tool_map = _copy_records(connection)
    _rewrite_json_columns(connection, provider_map, tool_map)
    _rewrite_workbench_refs(connection, provider_map)

    # The upgrade is intentionally breaking: old tables are no longer part of
    # the runtime after all rows and references have been rewritten.
    op.drop_index("api_tool_name_idx", table_name="api_tool_provider")
    op.drop_index("api_tool_provider_account_id_idx", table_name="api_tool_provider")
    op.drop_index("api_tool_provider_id_name_idx", table_name="api_tool")
    op.drop_index("api_tool_account_id_idx", table_name="api_tool")
    op.drop_table("api_tool")
    op.drop_table("api_tool_provider")
    op.drop_index("mcp_tool_provider_id_name_idx", table_name="mcp_tool")
    op.drop_index("mcp_tool_account_id_idx", table_name="mcp_tool")
    op.drop_table("mcp_tool")
    op.drop_index("mcp_tool_provider_name_idx", table_name="mcp_tool_provider")
    op.drop_index("mcp_tool_provider_account_id_idx", table_name="mcp_tool_provider")
    op.drop_table("mcp_tool_provider")


def downgrade():
    raise RuntimeError("统一工具注册迁移是一次性破坏性升级，不支持回滚")
