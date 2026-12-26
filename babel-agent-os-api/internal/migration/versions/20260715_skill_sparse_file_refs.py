"""store only changed Skill files and link unchanged files to the parent version"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "20260715_skill_sparse_file_refs"
down_revision = "20260715_skill_ops"
branch_labels = None
depends_on = None


def upgrade():
    inspector = sa.inspect(op.get_bind())
    if "skill_version" not in inspector.get_table_names():
        return
    columns = {column["name"] for column in inspector.get_columns("skill_version")}
    if "parent_version_id" not in columns:
        uuid_type = postgresql.UUID(as_uuid=True) if op.get_bind().dialect.name == "postgresql" else sa.String(length=36)
        op.add_column("skill_version", sa.Column("parent_version_id", uuid_type, nullable=True))
        op.create_index("skill_version_parent_version_id_idx", "skill_version", ["parent_version_id"])


def downgrade():
    inspector = sa.inspect(op.get_bind())
    if "skill_version" not in inspector.get_table_names():
        return
    columns = {column["name"] for column in inspector.get_columns("skill_version")}
    if "parent_version_id" in columns:
        op.drop_index("skill_version_parent_version_id_idx", table_name="skill_version")
        op.drop_column("skill_version", "parent_version_id")
