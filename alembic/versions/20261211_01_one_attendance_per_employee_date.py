"""enforce one attendance per employee and date

Revision ID: 20261211_01
Revises: a71f7f7f02d6
Create Date: 2026-12-11
"""

from datetime import time, timedelta, timezone
from typing import Sequence, Union
from zoneinfo import ZoneInfo

from alembic import op
import sqlalchemy as sa


revision: str = "20261211_01"
down_revision: Union[str, Sequence[str], None] = "a71f7f7f02d6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

INDIA_TZ = ZoneInfo("Asia/Kolkata")


def upgrade() -> None:
    bind = op.get_bind()
    attendances = sa.table(
        "attendances",
        sa.column("id", sa.Integer()),
        sa.column("employee_id", sa.Integer()),
        sa.column("date", sa.Date()),
        sa.column("check_in", sa.DateTime(timezone=True)),
        sa.column("check_out", sa.DateTime(timezone=True)),
        sa.column("status", sa.String()),
    )

    duplicate_groups = (
        sa.select(attendances.c.employee_id, attendances.c.date)
        .group_by(attendances.c.employee_id, attendances.c.date)
        .having(sa.func.count() > 1)
    )

    for employee_id, attendance_date in bind.execute(duplicate_groups):
        rows = bind.execute(
            sa.select(attendances)
            .where(
                attendances.c.employee_id == employee_id,
                attendances.c.date == attendance_date,
            )
            .order_by(attendances.c.check_in, attendances.c.id)
        ).mappings()
        sessions = list(rows)
        keeper = sessions[0]

        check_out = None
        if all(session["check_out"] is not None for session in sessions):
            check_out = max(session["check_out"] for session in sessions)

        if check_out is None:
            statuses = {session["status"] for session in sessions}
            status = (
                "HALF_DAY"
                if "HALF_DAY" in statuses
                else "LATE"
                if "LATE" in statuses
                else "PRESENT"
            )
        elif check_out - keeper["check_in"] < timedelta(hours=4):
            status = "HALF_DAY"
        else:
            check_in = keeper["check_in"]
            if check_in.tzinfo is None:
                check_in = check_in.replace(tzinfo=timezone.utc)
            local_check_in = check_in.astimezone(INDIA_TZ)
            status = (
                "LATE"
                if local_check_in.time().replace(tzinfo=None) > time(9)
                else "PRESENT"
            )

        bind.execute(
            attendances.update()
            .where(attendances.c.id == keeper["id"])
            .values(
                check_in=keeper["check_in"],
                check_out=check_out,
                status=status,
            )
        )
        bind.execute(
            attendances.delete().where(
                attendances.c.employee_id == employee_id,
                attendances.c.date == attendance_date,
                attendances.c.id != keeper["id"],
            )
        )

    op.drop_index(
        "uq_attendances_one_open_session",
        table_name="attendances",
    )
    op.create_index(
        "uq_attendances_employee_date",
        "attendances",
        ["employee_id", "date"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index(
        "uq_attendances_employee_date",
        table_name="attendances",
    )
    op.create_index(
        "uq_attendances_one_open_session",
        "attendances",
        ["employee_id"],
        unique=True,
        postgresql_where=sa.text("check_out IS NULL"),
        sqlite_where=sa.text("check_out IS NULL"),
    )
