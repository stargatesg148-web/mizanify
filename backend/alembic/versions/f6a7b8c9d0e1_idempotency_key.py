"""Add idempotency_key to assistance_requests

Revision ID: f6a7b8c9d0e1
Revises: e5f6a7b8c9d0
Create Date: 2026-11-26

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f6a7b8c9d0e1'
down_revision: Union[str, None] = 'e5f6a7b8c9d0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add idempotency_key column (nullable for existing rows)
    op.add_column('assistance_requests', sa.Column('idempotency_key', sa.String(64), nullable=True))
    # Add unique index on (beneficiary_id, idempotency_key)
    # SQLite allows multiple NULL values in unique index
    op.create_index(
        'ix_requests_beneficiary_idempotency',
        'assistance_requests',
        ['beneficiary_id', 'idempotency_key'],
        unique=True
    )


def downgrade() -> None:
    op.drop_index('ix_requests_beneficiary_idempotency', table_name='assistance_requests')
    op.drop_column('assistance_requests', 'idempotency_key')
