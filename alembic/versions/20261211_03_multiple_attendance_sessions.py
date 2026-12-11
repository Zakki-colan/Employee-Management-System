"""allow multiple attendance sessions per employee and date

Revision ID: 20261211_03
Revises: 20261211_02
Create Date: 2026-12-11
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "20261211_03"
down_revision: Union[str, Sequence[str], None] = "20261211_02"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_index("uq_attendances_employee_date", table_name="attendances")
    op.create_index(
        "uq_attendances_one_open_session",
        "attendances",
        ["employee_id"],
        unique=True,
        postgresql_where=sa.text("check_out IS NULL"),
        sqlite_where=sa.text("check_out IS NULL"),
    )


def downgrade() -> None:
    op.drop_index("uq_attendances_one_open_session", table_name="attendances")
    op.create_index(
        "uq_attendances_employee_date",
        "attendances",
        ["employee_id", "date"],
        unique=True,
    )
