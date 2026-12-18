"""add study plan task completions

Revision ID: a1c9e7b2d4f0
Revises: f7b2d4e9a1c6
Create Date: 2026-12-18 11:15:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a1c9e7b2d4f0'
down_revision: Union[str, Sequence[str], None] = 'f7b2d4e9a1c6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema. Adds study_plan_task_completions table."""
    op.create_table(
        'study_plan_task_completions',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('opportunity_id', sa.Integer(), nullable=False),
        sa.Column('task_key', sa.String(length=80), nullable=False),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ['opportunity_id'], ['opportunities.id'], ondelete='CASCADE'
        ),
        sa.ForeignKeyConstraint(['user_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint(
            'user_id',
            'opportunity_id',
            'task_key',
            name='uq_study_plan_task_completion',
        ),
    )
    op.create_index(
        op.f('ix_study_plan_task_completions_opportunity_id'),
        'study_plan_task_completions',
        ['opportunity_id'],
    )
    op.create_index(
        op.f('ix_study_plan_task_completions_user_id'),
        'study_plan_task_completions',
        ['user_id'],
    )


def downgrade() -> None:
    """Downgrade schema. Removes study_plan_task_completions table."""
    op.drop_index(
        op.f('ix_study_plan_task_completions_user_id'),
        table_name='study_plan_task_completions',
    )
    op.drop_index(
        op.f('ix_study_plan_task_completions_opportunity_id'),
        table_name='study_plan_task_completions',
    )
    op.drop_table('study_plan_task_completions')
