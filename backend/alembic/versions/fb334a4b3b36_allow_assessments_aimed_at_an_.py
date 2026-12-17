"""allow assessments aimed at an opportunity

Additive only: existing assessments keep their track and are not changed.

Revision ID: fb334a4b3b36
Revises: ca0e7dd913cc
Create Date: 2026-12-16 10:13:16.692260

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'fb334a4b3b36'
down_revision: Union[str, Sequence[str], None] = 'ca0e7dd913cc'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('assessments', sa.Column('opportunity_id', sa.Integer(), nullable=True))
    op.add_column('assessments', sa.Column('focus_label', sa.String(length=410), nullable=True))
    op.alter_column('assessments', 'career_field_id',
               existing_type=sa.INTEGER(),
               nullable=True)
    op.alter_column('assessments', 'technology_path_id',
               existing_type=sa.INTEGER(),
               nullable=True)
    op.create_index(op.f('ix_assessments_opportunity_id'), 'assessments', ['opportunity_id'], unique=False)
    op.create_index('uq_assessments_active_opportunity', 'assessments', ['opportunity_id'], unique=True, postgresql_where=sa.text("status = 'in_progress'"), sqlite_where=sa.text("status = 'in_progress'"))
    op.create_foreign_key('fk_assessments_opportunity_id_opportunities', 'assessments', 'opportunities', ['opportunity_id'], ['id'], ondelete='SET NULL')


def downgrade() -> None:
    """Downgrade schema.

    Fails without changing anything if targeted assessments exist: they have no
    track, so the old schema cannot hold them.
    """
    op.drop_constraint('fk_assessments_opportunity_id_opportunities', 'assessments', type_='foreignkey')
    op.drop_index('uq_assessments_active_opportunity', table_name='assessments', postgresql_where=sa.text("status = 'in_progress'"), sqlite_where=sa.text("status = 'in_progress'"))
    op.drop_index(op.f('ix_assessments_opportunity_id'), table_name='assessments')
    op.alter_column('assessments', 'technology_path_id',
               existing_type=sa.INTEGER(),
               nullable=False)
    op.alter_column('assessments', 'career_field_id',
               existing_type=sa.INTEGER(),
               nullable=False)
    op.drop_column('assessments', 'focus_label')
    op.drop_column('assessments', 'opportunity_id')
