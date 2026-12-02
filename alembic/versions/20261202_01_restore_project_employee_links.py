"""Restore the project employee association table when it is missing."""

import sqlalchemy as sa
from alembic import op


revision = "20261202_01"
down_revision = "9f16dee8d62a"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if not sa.inspect(op.get_bind()).has_table("project_employees"):
        op.create_table(
            "project_employees",
            sa.Column("project_id", sa.Integer(), nullable=False),
            sa.Column("employee_id", sa.Integer(), nullable=False),
            sa.ForeignKeyConstraint(
                ["project_id"],
                ["projects.id"],
                ondelete="CASCADE",
            ),
            sa.ForeignKeyConstraint(
                ["employee_id"],
                ["employees.id"],
                ondelete="CASCADE",
            ),
            sa.PrimaryKeyConstraint("project_id", "employee_id"),
        )


def downgrade() -> None:
    if sa.inspect(op.get_bind()).has_table("project_employees"):
        op.drop_table("project_employees")
