"""add opportunities table

Additive only: no existing table or record is changed.

Revision ID: 18985d5e862a
Revises: b7c41e9d2a58
Create Date: 2026-12-16 00:00:56.568962

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '18985d5e862a'
down_revision: Union[str, Sequence[str], None] = 'b7c41e9d2a58'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'opportunities',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('title', sa.String(length=200), nullable=False),
        sa.Column('company_name', sa.String(length=200), nullable=False),
        sa.Column('job_description', sa.Text(), nullable=False),
        sa.Column('application_deadline', sa.Date(), nullable=True),
        sa.Column('job_url', sa.String(length=2048), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(
        op.f('ix_opportunities_user_id'),
        'opportunities',
        ['user_id'],
        unique=False,
    )


def downgrade() -> None:
    """Downgrade schema.

    Deletes every saved opportunity.
    """
    op.drop_index(op.f('ix_opportunities_user_id'), table_name='opportunities')
    op.drop_table('opportunities')
