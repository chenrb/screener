"""add ma_daily table

Revision ID: 15a2476314b7
Revises: ead3ed71e3bb
Create Date: 2026-04-02 23:03:49.459508

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql


# revision identifiers, used by Alembic.
revision: str = '15a2476314b7'
down_revision: Union[str, Sequence[str], None] = 'ead3ed71e3bb'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'ma_daily',
        sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column('code', sa.String(10), nullable=False),
        sa.Column('trade_date', sa.Date(), nullable=False),
        sa.Column('ma5', sa.Numeric(10, 3), nullable=True),
        sa.Column('ma10', sa.Numeric(10, 3), nullable=True),
        sa.Column('ma20', sa.Numeric(10, 3), nullable=True),
        sa.Column('ma50', sa.Numeric(10, 3), nullable=True),
        sa.Column('ma120', sa.Numeric(10, 3), nullable=True),
        sa.Column('ma250', sa.Numeric(10, 3), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('code', 'trade_date', name='uq_ma_daily_code_date'),
    )
    op.create_index('idx_ma_daily_date', 'ma_daily', ['trade_date'])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index('idx_ma_daily_date', table_name='ma_daily')
    op.drop_table('ma_daily')
