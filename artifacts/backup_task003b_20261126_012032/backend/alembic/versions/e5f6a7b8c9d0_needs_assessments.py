"""needs assessments and structured need records

Revision ID: e5f6a7b8c9d0
Revises: d4e5f6a7b8c9
Create Date: 2026-11-25 22:50:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e5f6a7b8c9d0'
down_revision: Union[str, None] = 'd4e5f6a7b8c9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'needs_assessments',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('household_id', sa.Integer(), nullable=True),
        sa.Column('request_id', sa.Integer(), nullable=True),
        sa.Column('organization_id', sa.Integer(), nullable=False),
        sa.Column('author_id', sa.Integer(), nullable=False),
        sa.Column('status', sa.String(length=20), nullable=False, server_default='draft'),
        sa.Column('revision', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('revision_of_id', sa.Integer(), nullable=True),
        sa.Column('information_sources', sa.Text(), nullable=True),
        sa.Column('missing_information', sa.Text(), nullable=True),
        sa.Column('reviewer_comments', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['household_id'], ['households.id']),
        sa.ForeignKeyConstraint(['request_id'], ['assistance_requests.id']),
        sa.ForeignKeyConstraint(['organization_id'], ['organizations.id']),
        sa.ForeignKeyConstraint(['author_id'], ['users.id']),
        sa.ForeignKeyConstraint(['revision_of_id'], ['needs_assessments.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_needs_assessments_id', 'needs_assessments', ['id'], unique=False)
    op.create_index('ix_needs_assessments_household_id', 'needs_assessments', ['household_id'], unique=False)
    op.create_index('ix_needs_assessments_request_id', 'needs_assessments', ['request_id'], unique=False)
    op.create_index('ix_needs_assessments_organization_id', 'needs_assessments', ['organization_id'], unique=False)
    op.create_index('ix_needs_assessments_status', 'needs_assessments', ['status'], unique=False)
    op.create_index('ix_needs_assessments_org_status', 'needs_assessments', ['organization_id', 'status'], unique=False)

    op.create_table(
        'need_records',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('assessment_id', sa.Integer(), nullable=False),
        sa.Column('category', sa.String(length=100), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('reported_need', sa.Text(), nullable=True),
        sa.Column('source', sa.String(length=30), nullable=False, server_default='reported'),
        sa.Column('date_reported', sa.DateTime(), nullable=True),
        sa.Column('member_id', sa.Integer(), nullable=True),
        sa.Column('explanation', sa.Text(), nullable=True),
        sa.Column('status', sa.String(length=30), nullable=False, server_default='reported'),
        sa.Column('reviewer_observations', sa.Text(), nullable=True),
        sa.Column('missing_info', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['assessment_id'], ['needs_assessments.id']),
        sa.ForeignKeyConstraint(['member_id'], ['family_members.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_need_records_id', 'need_records', ['id'], unique=False)
    op.create_index('ix_need_records_assessment_id', 'need_records', ['assessment_id'], unique=False)
    op.create_index('ix_need_records_assessment_category', 'need_records', ['assessment_id', 'category'], unique=False)

    op.create_table(
        'assessment_history',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('assessment_id', sa.Integer(), nullable=False),
        sa.Column('previous_status', sa.String(length=20), nullable=True),
        sa.Column('new_status', sa.String(length=20), nullable=False),
        sa.Column('changed_by', sa.Integer(), nullable=False),
        sa.Column('reason', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['assessment_id'], ['needs_assessments.id']),
        sa.ForeignKeyConstraint(['changed_by'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_assessment_history_id', 'assessment_history', ['id'], unique=False)
    op.create_index('ix_assessment_history_assessment_id', 'assessment_history', ['assessment_id'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_assessment_history_assessment_id', table_name='assessment_history')
    op.drop_index('ix_assessment_history_id', table_name='assessment_history')
    op.drop_table('assessment_history')

    op.drop_index('ix_need_records_assessment_category', table_name='need_records')
    op.drop_index('ix_need_records_assessment_id', table_name='need_records')
    op.drop_index('ix_need_records_id', table_name='need_records')
    op.drop_table('need_records')

    op.drop_index('ix_needs_assessments_org_status', table_name='needs_assessments')
    op.drop_index('ix_needs_assessments_status', table_name='needs_assessments')
    op.drop_index('ix_needs_assessments_organization_id', table_name='needs_assessments')
    op.drop_index('ix_needs_assessments_request_id', table_name='needs_assessments')
    op.drop_index('ix_needs_assessments_household_id', table_name='needs_assessments')
    op.drop_index('ix_needs_assessments_id', table_name='needs_assessments')
    op.drop_table('needs_assessments')