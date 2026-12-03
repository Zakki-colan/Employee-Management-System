"""add employee lifecycle fields

Revision ID: f7fb5a169624
Revises: 20261203_01
Create Date: 2026-12-03 18:22:38.524845

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f7fb5a169624'
down_revision: Union[str, Sequence[str], None] = '20261203_01'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "employees",
        sa.Column("employment_status", sa.String(length=30), nullable=True),
    )
    op.add_column(
        "employees",
        sa.Column("onboarding_checklist", sa.JSON(), nullable=True),
    )
    op.add_column(
        "employees",
        sa.Column("offboarding_checklist", sa.JSON(), nullable=True),
    )
    op.add_column(
        "employees",
        sa.Column(
            "onboarding_completed_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )
    op.add_column(
        "employees",
        sa.Column(
            "offboarding_started_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )
    op.add_column(
        "employees",
        sa.Column(
            "offboarding_completed_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )

    op.execute(
        """
        UPDATE employees
        SET employment_status = 'ACTIVE',
            onboarding_checklist = '{}'::json,
            offboarding_checklist = '{}'::json
        """
    )

    op.alter_column(
        "employees",
        "employment_status",
        existing_type=sa.String(length=30),
        nullable=False,
    )
    op.alter_column(
        "employees",
        "onboarding_checklist",
        existing_type=sa.JSON(),
        nullable=False,
    )
    op.alter_column(
        "employees",
        "offboarding_checklist",
        existing_type=sa.JSON(),
        nullable=False,
    )


def downgrade() -> None:
    op.drop_column("employees", "offboarding_completed_at")
    op.drop_column("employees", "offboarding_started_at")
    op.drop_column("employees", "onboarding_completed_at")
    op.drop_column("employees", "offboarding_checklist")
    op.drop_column("employees", "onboarding_checklist")
    op.drop_column("employees", "employment_status")
