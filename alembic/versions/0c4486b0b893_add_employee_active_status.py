"""add employee active status

Revision ID: 0c4486b0b893
Revises: 20261207_02
Create Date: 2026-12-07 18:07:59.134568

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = '0c4486b0b893'
down_revision: Union[str, Sequence[str], None] = '20261207_02'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "employees",
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
    )


def downgrade() -> None:
    op.drop_column("employees", "is_active")
