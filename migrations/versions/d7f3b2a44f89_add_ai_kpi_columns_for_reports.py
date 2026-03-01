"""add ai kpi columns for reports

Revision ID: d7f3b2a44f89
Revises: 9c4af7aa6b11
Create Date: 2026-03-01 03:05:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "d7f3b2a44f89"
down_revision = "9c4af7aa6b11"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("assessment_attempts", schema=None) as batch_op:
        batch_op.add_column(sa.Column("overall_confidence", sa.Float(), nullable=True))
        batch_op.add_column(sa.Column("overall_accuracy", sa.Float(), nullable=True))
        batch_op.add_column(sa.Column("report_json", sa.Text(), nullable=True))

    with op.batch_alter_table("question_responses", schema=None) as batch_op:
        batch_op.add_column(sa.Column("score_pct", sa.Float(), nullable=True))
        batch_op.add_column(sa.Column("confidence_pct", sa.Float(), nullable=True))
        batch_op.add_column(sa.Column("accuracy_pct", sa.Float(), nullable=True))
        batch_op.add_column(sa.Column("ai_summary", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("ai_improvements", sa.Text(), nullable=True))


def downgrade():
    with op.batch_alter_table("question_responses", schema=None) as batch_op:
        batch_op.drop_column("ai_improvements")
        batch_op.drop_column("ai_summary")
        batch_op.drop_column("accuracy_pct")
        batch_op.drop_column("confidence_pct")
        batch_op.drop_column("score_pct")

    with op.batch_alter_table("assessment_attempts", schema=None) as batch_op:
        batch_op.drop_column("report_json")
        batch_op.drop_column("overall_accuracy")
        batch_op.drop_column("overall_confidence")
