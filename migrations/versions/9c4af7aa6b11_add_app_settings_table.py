"""add app settings table

Revision ID: 9c4af7aa6b11
Revises: 2b1fd45390ef
Create Date: 2026-03-01 02:05:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "9c4af7aa6b11"
down_revision = "2b1fd45390ef"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "app_settings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("key", sa.String(length=120), nullable=False),
        sa.Column("value", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("key"),
    )
    with op.batch_alter_table("app_settings", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_app_settings_key"), ["key"], unique=True)


def downgrade():
    with op.batch_alter_table("app_settings", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_app_settings_key"))
    op.drop_table("app_settings")
