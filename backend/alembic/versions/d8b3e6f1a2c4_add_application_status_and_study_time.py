"""add application status and study time

Revision ID: d8b3e6f1a2c4
Revises: c4f1a7e2b9d0
Create Date: 2026-12-16 18:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd8b3e6f1a2c4'
down_revision: Union[str, Sequence[str], None] = 'c4f1a7e2b9d0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema. Existing jobs become "interested"."""
    op.add_column(
        'opportunities',
        sa.Column(
            'application_status',
            sa.String(length=20),
            server_default='interested',
            nullable=False,
        ),
    )
    op.add_column(
        'student_profiles',
        sa.Column('daily_study_minutes', sa.Integer(), nullable=True),
    )


def downgrade() -> None:
    """Downgrade schema. Application statuses and study times are lost."""
    op.drop_column('student_profiles', 'daily_study_minutes')
    op.drop_column('opportunities', 'application_status')
