"""Track the embedding configuration used to build each dataset index."""

from alembic import op
import sqlalchemy as sa


revision = "20260715_dataset_embedding_fingerprint"
down_revision = "20260715_skill_ops"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "dataset",
        sa.Column("embedding_fingerprint", sa.String(length=128), nullable=False, server_default=""),
    )
    op.add_column(
        "dataset",
        sa.Column("embedding_reindex_required", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column(
        "dataset",
        sa.Column("index_manifest", sa.JSON(), nullable=False, server_default="{}"),
    )


def downgrade():
    op.drop_column("dataset", "index_manifest")
    op.drop_column("dataset", "embedding_reindex_required")
    op.drop_column("dataset", "embedding_fingerprint")
