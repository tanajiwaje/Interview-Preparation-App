"""roles category link reports

Revision ID: e6690501dbd6
Revises: b56b836114ea
Create Date: 2026-03-01 00:59:40.151825

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'e6690501dbd6'
down_revision = 'b56b836114ea'
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    attempt_cols = {c["name"] for c in inspector.get_columns("assessment_attempts")}
    if "generated_report" not in attempt_cols:
        with op.batch_alter_table("assessment_attempts", schema=None) as batch_op:
            batch_op.add_column(sa.Column("generated_report", sa.Text(), nullable=True))

    assessment_cols = {c["name"] for c in inspector.get_columns("assessments")}
    if "category_id" not in assessment_cols:
        with op.batch_alter_table("assessments", schema=None) as batch_op:
            batch_op.add_column(sa.Column("category_id", sa.Integer(), nullable=True))

    category_id = bind.execute(sa.text("SELECT id FROM categories ORDER BY id LIMIT 1")).scalar()
    if category_id is None:
        bind.execute(
            sa.text(
                "INSERT INTO categories (name, is_active, created_at, updated_at) "
                "VALUES (:name, :is_active, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
            ),
            {"name": "General", "is_active": True},
        )
        category_id = bind.execute(sa.text("SELECT id FROM categories ORDER BY id LIMIT 1")).scalar()

    bind.execute(
        sa.text("UPDATE assessments SET category_id = :category_id WHERE category_id IS NULL"),
        {"category_id": category_id},
    )

    inspector = sa.inspect(bind)
    fk_names = {fk.get("name") for fk in inspector.get_foreign_keys("assessments")}
    fk_name = "fk_assessments_category_id_categories"
    with op.batch_alter_table("assessments", schema=None) as batch_op:
        if fk_name not in fk_names:
            batch_op.create_foreign_key(fk_name, "categories", ["category_id"], ["id"])
        batch_op.alter_column("category_id", existing_type=sa.Integer(), nullable=False)

    user_cols = {c["name"] for c in inspector.get_columns("users")}
    if "role" not in user_cols:
        with op.batch_alter_table("users", schema=None) as batch_op:
            batch_op.add_column(
                sa.Column("role", sa.String(length=20), nullable=True, server_default="user")
            )

    bind.execute(sa.text("UPDATE users SET role = 'user' WHERE role IS NULL"))
    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.alter_column("role", existing_type=sa.String(length=20), nullable=False)


def downgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    user_cols = {c["name"] for c in inspector.get_columns("users")}
    if "role" in user_cols:
        with op.batch_alter_table("users", schema=None) as batch_op:
            batch_op.drop_column("role")

    assessment_cols = {c["name"] for c in inspector.get_columns("assessments")}
    if "category_id" in assessment_cols:
        fk_names = {fk.get("name") for fk in inspector.get_foreign_keys("assessments")}
        with op.batch_alter_table("assessments", schema=None) as batch_op:
            if "fk_assessments_category_id_categories" in fk_names:
                batch_op.drop_constraint("fk_assessments_category_id_categories", type_="foreignkey")
            batch_op.drop_column("category_id")

    attempt_cols = {c["name"] for c in inspector.get_columns("assessment_attempts")}
    if "generated_report" in attempt_cols:
        with op.batch_alter_table("assessment_attempts", schema=None) as batch_op:
            batch_op.drop_column("generated_report")
