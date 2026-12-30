"""case assignment history

Revision ID: d4e5f6a7b8c9
Revises: c3d4e5f6a7b8
Create Date: 2026-11-25 21:40:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd4e5f6a7b8c9'
down_revision: Union[str, None] = 'c3d4e5f6a7b8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'case_assignment_history',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('request_id', sa.Integer(), nullable=False),
        sa.Column('assigned_worker_id', sa.Integer(), nullable=True),
        sa.Column('assigned_by', sa.Integer(), nullable=False),
        sa.Column('reason', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['request_id'], ['assistance_requests.id']),
        sa.ForeignKeyConstraint(['assigned_worker_id'], ['users.id']),
        sa.ForeignKeyConstraint(['assigned_by'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_case_assignment_history_id', 'case_assignment_history', ['id'], unique=False)
    op.create_index('ix_case_assignment_history_request_id', 'case_assignment_history', ['request_id'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_case_assignment_history_request_id', table_name='case_assignment_history')
    op.drop_index('ix_case_assignment_history_id', table_name='case_assignment_history')
    op.drop_table('case_assignment_history')