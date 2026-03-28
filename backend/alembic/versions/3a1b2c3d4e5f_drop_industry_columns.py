"""drop industry columns from stock_list

Revision ID: 3a1b2c3d4e5f
Revises: 2c23b1df52b9
Create Date: 2026-03-28
"""
import sqlalchemy as sa
from alembic import op

revision = '3a1b2c3d4e5f'
down_revision = '2c23b1df52b9'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_column('stock_list', 'industry')
    op.drop_column('stock_list', 'industry_classification')


def downgrade() -> None:
    op.add_column('stock_list', sa.Column('industry', sa.String(length=20), nullable=True))
    op.add_column('stock_list', sa.Column('industry_classification', sa.String(length=20), nullable=True))
