"""Geração com IA por elementos: tentativas do arranjo e composições de cada pedido.

Revision ID: c4e7a1f9d352
Revises: b81e4d0c6a25
Create Date: 2026-12-09 23:00:00

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "c4e7a1f9d352"
down_revision: Union[str, Sequence[str], None] = "b81e4d0c6a25"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "montador_geracao_ia",
        sa.Column("tentativas", sa.Integer(), nullable=False, server_default="1"),
    )
    op.add_column(
        "montador_geracao_ia",
        sa.Column("composicoes", sa.Integer(), nullable=False, server_default="0"),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("montador_geracao_ia", "composicoes")
    op.drop_column("montador_geracao_ia", "tentativas")
