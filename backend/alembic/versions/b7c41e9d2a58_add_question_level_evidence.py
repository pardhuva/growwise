"""add question-level evidence references

Additive only: existing evidence, answers and skill states are not changed.

Revision ID: b7c41e9d2a58
Revises: 67297d494508
Create Date: 2026-12-15 23:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b7c41e9d2a58'
down_revision: Union[str, Sequence[str], None] = '67297d494508'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'learning_evidence_questions',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('evidence_id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('question_id', sa.Integer(), nullable=False),
        sa.Column('difficulty', sa.String(length=30), nullable=False),
        sa.Column('is_correct', sa.Boolean(), nullable=True),
        sa.Column('counts_as_evidence', sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(['evidence_id'], ['learning_evidence.id']),
        sa.ForeignKeyConstraint(['question_id'], ['questions.id'], ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('evidence_id', 'question_id', name='uq_evidence_question'),
    )
    op.create_index(
        op.f('ix_learning_evidence_questions_question_id'),
        'learning_evidence_questions',
        ['question_id'],
        unique=False,
    )
    op.create_index(
        op.f('ix_learning_evidence_questions_user_id'),
        'learning_evidence_questions',
        ['user_id'],
        unique=False,
    )
    op.create_index(
        'uq_evidence_question_counted_once',
        'learning_evidence_questions',
        ['user_id', 'question_id'],
        unique=True,
        postgresql_where=sa.text('counts_as_evidence'),
        sqlite_where=sa.text('counts_as_evidence'),
    )
    op.add_column(
        'student_skill_states',
        sa.Column('evidence_units', sa.Float(), nullable=True),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('student_skill_states', 'evidence_units')
    op.drop_table('learning_evidence_questions')
