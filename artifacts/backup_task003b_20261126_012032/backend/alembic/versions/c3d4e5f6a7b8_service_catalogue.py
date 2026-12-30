"""service catalogue lifecycle, availability, requirements, categories

Revision ID: c3d4e5f6a7b8
Revises: b2c3d4e5f6a7
Create Date: 2026-11-25 21:20:00.000000

"""
from datetime import datetime
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c3d4e5f6a7b8'
down_revision: Union[str, None] = 'b2c3d4e5f6a7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('services') as batch_op:
        batch_op.add_column(sa.Column('service_code', sa.String(length=50), nullable=True))
        batch_op.add_column(sa.Column('department', sa.String(length=150), nullable=True))
        batch_op.add_column(sa.Column('coverage_area', sa.String(length=255), nullable=True))
        batch_op.add_column(sa.Column('status', sa.String(length=20), nullable=False, server_default='draft'))
        batch_op.add_column(sa.Column('availability', sa.String(length=20), nullable=False, server_default='unknown'))
        batch_op.add_column(sa.Column('published_conditions', sa.Text(), nullable=True))
        batch_op.add_column(sa.Column('contact_info', sa.Text(), nullable=True))
        batch_op.add_column(sa.Column('internal_notes', sa.Text(), nullable=True))
        batch_op.add_column(sa.Column('created_by', sa.Integer(), nullable=True))
        batch_op.create_foreign_key('fk_services_created_by', 'users', ['created_by'], ['id'])

    op.create_index('ix_services_service_code', 'services', ['service_code'], unique=True)
    op.create_index('ix_services_category', 'services', ['category'], unique=False)
    op.create_index('ix_services_status', 'services', ['status'], unique=False)
    op.create_index('ix_services_org_status', 'services', ['organization_id', 'status'], unique=False)

    # Preserve existing behaviour: previously active services become published.
    op.execute(
        "UPDATE services SET status = CASE WHEN is_active = 1 THEN 'published' ELSE 'draft' END"
    )

    # Configurable service categories
    op.create_table(
        'service_categories',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('name_en', sa.String(length=100), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('name', name='uq_service_category_name'),
    )
    op.create_index('ix_service_categories_id', 'service_categories', ['id'], unique=False)

    cat_table = sa.table(
        'service_categories',
        sa.column('name', sa.String),
        sa.column('name_en', sa.String),
        sa.column('is_active', sa.Boolean),
        sa.column('created_at', sa.DateTime),
    )
    now = datetime.utcnow()
    op.bulk_insert(cat_table, [
        {'name': 'المساعدة الغذائية', 'name_en': 'Food assistance', 'is_active': True, 'created_at': now},
        {'name': 'المساعدة النقدية', 'name_en': 'Cash assistance', 'is_active': True, 'created_at': now},
        {'name': 'المأوى والإسكان', 'name_en': 'Shelter and housing', 'is_active': True, 'created_at': now},
        {'name': 'الدعم الصحي', 'name_en': 'Health support', 'is_active': True, 'created_at': now},
        {'name': 'التعليم', 'name_en': 'Education', 'is_active': True, 'created_at': now},
        {'name': 'الحماية', 'name_en': 'Protection', 'is_active': True, 'created_at': now},
        {'name': 'الدعم المتعلق بالإعاقة', 'name_en': 'Disability-related support', 'is_active': True, 'created_at': now},
        {'name': 'الخدمات الاجتماعية', 'name_en': 'Social services', 'is_active': True, 'created_at': now},
        {'name': 'المساعدة الطارئة', 'name_en': 'Emergency assistance', 'is_active': True, 'created_at': now},
        {'name': 'أخرى', 'name_en': 'Other', 'is_active': True, 'created_at': now},
    ])

    # Structured service requirements
    op.create_table(
        'service_requirements',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('service_id', sa.Integer(), nullable=False),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('title_en', sa.String(length=255), nullable=True),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('description_en', sa.Text(), nullable=True),
        sa.Column('instructions', sa.Text(), nullable=True),
        sa.Column('requirement_type', sa.String(length=50), nullable=False, server_default='document'),
        sa.Column('is_required', sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column('display_order', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['service_id'], ['services.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_service_requirements_id', 'service_requirements', ['id'], unique=False)
    op.create_index('ix_service_requirements_service_id', 'service_requirements', ['service_id'], unique=False)
    op.create_index('ix_service_requirements_service_order', 'service_requirements', ['service_id', 'display_order'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_service_requirements_service_order', table_name='service_requirements')
    op.drop_index('ix_service_requirements_service_id', table_name='service_requirements')
    op.drop_index('ix_service_requirements_id', table_name='service_requirements')
    op.drop_table('service_requirements')

    op.drop_index('ix_service_categories_id', table_name='service_categories')
    op.drop_table('service_categories')

    op.drop_index('ix_services_org_status', table_name='services')
    op.drop_index('ix_services_status', table_name='services')
    op.drop_index('ix_services_category', table_name='services')
    op.drop_index('ix_services_service_code', table_name='services')

    with op.batch_alter_table('services') as batch_op:
        batch_op.drop_constraint('fk_services_created_by', type_='foreignkey')
        batch_op.drop_column('created_by')
        batch_op.drop_column('internal_notes')
        batch_op.drop_column('contact_info')
        batch_op.drop_column('published_conditions')
        batch_op.drop_column('availability')
        batch_op.drop_column('status')
        batch_op.drop_column('coverage_area')
        batch_op.drop_column('department')
        batch_op.drop_column('service_code')