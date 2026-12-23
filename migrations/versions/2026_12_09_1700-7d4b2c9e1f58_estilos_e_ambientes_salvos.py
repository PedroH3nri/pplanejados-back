"""Estilos do montador e ambientes salvos (planta e móveis com nome, tipo e versão).

Revision ID: 7d4b2c9e1f58
Revises: 5c2e8a1f7b31
Create Date: 2026-12-09 17:00:00

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "7d4b2c9e1f58"
down_revision: Union[str, Sequence[str], None] = "5c2e8a1f7b31"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "montador_estilo",
        sa.Column("id", sa.String(length=40), primary_key=True),
        sa.Column("nome", sa.String(length=80), nullable=False),
        sa.Column("dados", sa.JSON(), nullable=False),
        sa.Column("ativo", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column(
            "atualizado_em",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_table(
        "montador_ambiente",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("nome", sa.String(length=80), nullable=False),
        sa.Column("tipo", sa.String(length=20), nullable=False),
        sa.Column("estilo", sa.String(length=40), nullable=False),
        sa.Column("orcamento", sa.String(length=20), nullable=True),
        sa.Column("comodo", sa.String(length=80), nullable=True),
        sa.Column("versao", sa.Integer(), server_default="1", nullable=False),
        sa.Column("dados", sa.JSON(), nullable=False),
        sa.Column("moveis", sa.Integer(), server_default="0", nullable=False),
        sa.Column("ativo", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("autor", sa.String(length=80), nullable=False),
        sa.Column(
            "atualizado_em",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index("ix_montador_ambiente_tipo", "montador_ambiente", ["tipo"])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index("ix_montador_ambiente_tipo", table_name="montador_ambiente")
    op.drop_table("montador_ambiente")
    op.drop_table("montador_estilo")
