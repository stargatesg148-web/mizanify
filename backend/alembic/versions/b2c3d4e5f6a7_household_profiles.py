"""household profiles and family member extensions

Revision ID: b2c3d4e5f6a7
Revises: c7a241df8a53
Create Date: 2026-11-25 19:55:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b2c3d4e5f6a7'
down_revision: Union[str, None] = 'c7a241df8a53'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'households',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('household_reference', sa.String(length=50), nullable=False),
        sa.Column('primary_beneficiary_id', sa.Integer(), nullable=False),
        sa.Column('organization_id', sa.Integer(), nullable=True),
        sa.Column('contact_phone', sa.String(length=50), nullable=True),
        sa.Column('contact_email', sa.String(length=255), nullable=True),
        sa.Column('address', sa.Text(), nullable=True),
        sa.Column('city', sa.String(length=100), nullable=True),
        sa.Column('district', sa.String(length=100), nullable=True),
        sa.Column('household_size', sa.Integer(), nullable=True),
        sa.Column('housing_type', sa.String(length=50), nullable=True),
        sa.Column('housing_status', sa.String(length=50), nullable=True),
        sa.Column('living_conditions', sa.Text(), nullable=True),
        sa.Column('information_status', sa.String(length=20), nullable=False, server_default='not_provided'),
        sa.Column('record_status', sa.String(length=20), nullable=False, server_default='active'),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['primary_beneficiary_id'], ['users.id']),
        sa.ForeignKeyConstraint(['organization_id'], ['organizations.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('household_reference'),
        sa.UniqueConstraint('primary_beneficiary_id'),
    )
    op.create_index('ix_households_id', 'households', ['id'], unique=False)
    op.create_index('ix_households_household_reference', 'households', ['household_reference'], unique=True)
    op.create_index('ix_households_primary_beneficiary_id', 'households', ['primary_beneficiary_id'], unique=True)
    op.create_index('ix_households_organization_id', 'households', ['organization_id'], unique=False)
    op.create_index('ix_households_record_status', 'households', ['record_status'], unique=False)
    op.create_index('ix_households_org_status', 'households', ['organization_id', 'record_status'], unique=False)

    with op.batch_alter_table('family_members') as batch_op:
        batch_op.add_column(sa.Column('household_id', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('member_status', sa.String(length=20), nullable=False, server_default='active'))
        batch_op.add_column(sa.Column('support_needs', sa.Text(), nullable=True))
        batch_op.add_column(sa.Column('notes', sa.Text(), nullable=True))
        batch_op.create_foreign_key('fk_family_members_household_id', 'households', ['household_id'], ['id'])

    op.create_index('ix_family_members_household_id', 'family_members', ['household_id'], unique=False)
    op.create_index('ix_family_members_member_status', 'family_members', ['member_status'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_family_members_member_status', table_name='family_members')
    op.drop_index('ix_family_members_household_id', table_name='family_members')

    with op.batch_alter_table('family_members') as batch_op:
        batch_op.drop_constraint('fk_family_members_household_id', type_='foreignkey')
        batch_op.drop_column('notes')
        batch_op.drop_column('support_needs')
        batch_op.drop_column('member_status')
        batch_op.drop_column('household_id')

    op.drop_index('ix_households_org_status', table_name='households')
    op.drop_index('ix_households_record_status', table_name='households')
    op.drop_index('ix_households_organization_id', table_name='households')
    op.drop_index('ix_households_primary_beneficiary_id', table_name='households')
    op.drop_index('ix_households_household_reference', table_name='households')
    op.drop_index('ix_households_id', table_name='households')
    op.drop_table('households')