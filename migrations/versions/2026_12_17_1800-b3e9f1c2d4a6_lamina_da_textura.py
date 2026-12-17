"""Veio da madeira no render (lâmina fina ou veio marcado) em cada textura do montador.

Revision ID: b3e9f1c2d4a6
Revises: a8d2c5e7f041
Create Date: 2026-12-17 18:00:00

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "b3e9f1c2d4a6"
down_revision: Union[str, Sequence[str], None] = "a8d2c5e7f041"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "montador_textura",
        sa.Column("lamina", sa.String(length=10), server_default="fina", nullable=False),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("montador_textura", "lamina")
