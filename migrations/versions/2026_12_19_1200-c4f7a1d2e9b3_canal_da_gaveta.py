"""Fundo e altura do canal da base da gaveta nos ajustes da empresa.

Revision ID: c4f7a1d2e9b3
Revises: b3e9f1c2d4a6
Create Date: 2026-12-19 12:00:00

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "c4f7a1d2e9b3"
down_revision: Union[str, Sequence[str], None] = "b3e9f1c2d4a6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "configuracao_empresa",
        sa.Column("canal_gaveta_prof", sa.Integer(), server_default="8", nullable=False),
    )
    op.add_column(
        "configuracao_empresa",
        sa.Column("canal_gaveta_alt", sa.Integer(), server_default="10", nullable=False),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("configuracao_empresa", "canal_gaveta_alt")
    op.drop_column("configuracao_empresa", "canal_gaveta_prof")
