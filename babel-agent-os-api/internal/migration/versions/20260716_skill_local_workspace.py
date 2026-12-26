"""store Skill current workspaces outside the relational JSON payload"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "20260716_skill_local_workspace"
down_revision = "20260715_skill_sparse_file_refs"
branch_labels = None
depends_on = None


def upgrade():
    inspector = sa.inspect(op.get_bind())
    if "skill" not in inspector.get_table_names():
        return
    existing = {column["name"] for column in inspector.get_columns("skill")}
    json_type = (
        postgresql.JSONB(astext_type=sa.Text())
        if op.get_bind().dialect.name == "postgresql"
        else sa.JSON()
    )
    additions = {
        "storage_prefix": sa.String(length=512),
        "draft_manifest": json_type,
        "working_tree_status": sa.String(length=32),
        "working_tree_skill_md_hash": sa.String(length=128),
        "working_tree_package_hash": sa.String(length=128),
    }
    for name, column_type in additions.items():
        if name not in existing:
            op.add_column("skill", sa.Column(name, column_type, nullable=True))
    op.execute(
        sa.text(
            "UPDATE skill SET storage_prefix = COALESCE(storage_prefix, ''), "
            "draft_manifest = COALESCE(draft_manifest, '[]'), "
            "working_tree_status = COALESCE(working_tree_status, 'synced'), "
            "working_tree_skill_md_hash = COALESCE(working_tree_skill_md_hash, ''), "
            "working_tree_package_hash = COALESCE(working_tree_package_hash, '')"
        )
    )
    if not any(index["name"] == "uq_skill_display_name" for index in inspector.get_indexes("skill")):
        op.create_index("uq_skill_display_name", "skill", ["display_name"], unique=True)


def downgrade():
    inspector = sa.inspect(op.get_bind())
    if "skill" not in inspector.get_table_names():
        return
    existing = {column["name"] for column in inspector.get_columns("skill")}
    for name in (
        "working_tree_package_hash",
        "working_tree_skill_md_hash",
        "working_tree_status",
        "draft_manifest",
        "storage_prefix",
    ):
        if name in existing:
            op.drop_column("skill", name)
    inspector = sa.inspect(op.get_bind())
    if any(index["name"] == "uq_skill_display_name" for index in inspector.get_indexes("skill")):
        op.drop_index("uq_skill_display_name", table_name="skill")
