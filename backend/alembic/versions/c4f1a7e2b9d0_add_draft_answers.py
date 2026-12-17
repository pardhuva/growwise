"""add draft answers

Revision ID: c4f1a7e2b9d0
Revises: be75d322dc9f
Create Date: 2026-12-16 17:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c4f1a7e2b9d0'
down_revision: Union[str, Sequence[str], None] = 'be75d322dc9f'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        'assessment_questions',
        sa.Column('draft_answer', sa.String(length=255), nullable=True),
    )


def downgrade() -> None:
    """Downgrade schema. Answers saved but not yet submitted are lost."""
    op.drop_column('assessment_questions', 'draft_answer')
