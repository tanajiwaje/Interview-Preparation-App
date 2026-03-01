"""add video path to question responses

Revision ID: 2b1fd45390ef
Revises: e6690501dbd6
Create Date: 2026-03-01 01:25:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "2b1fd45390ef"
down_revision = "e6690501dbd6"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("question_responses", schema=None) as batch_op:
        batch_op.add_column(sa.Column("video_path", sa.String(length=255), nullable=True))


def downgrade():
    with op.batch_alter_table("question_responses", schema=None) as batch_op:
        batch_op.drop_column("video_path")
