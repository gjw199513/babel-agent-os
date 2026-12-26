"""Add icon field to assistant table

Revision ID: 20250510180000
Revises: 2a1f3423e94c
Create Date: 2025-05-10 18:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '20250510180000'
down_revision = '2a1f3423e94c'
branch_labels = None
depends_on = None


def upgrade():
    # 添加icon字段
    op.add_column('structured_service', sa.Column('icon', sa.String(length=255), nullable=True, server_default=sa.text("''::character varying")))


def downgrade():
    # 删除icon字段
    op.drop_column('structured_service', 'icon') 