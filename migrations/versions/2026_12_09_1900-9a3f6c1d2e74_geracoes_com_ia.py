"""Registro das gerações de ambiente com IA (limite diário e tokens).

Revision ID: 9a3f6c1d2e74
Revises: 7d4b2c9e1f58
Create Date: 2026-12-09 19:00:00

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "9a3f6c1d2e74"
down_revision: Union[str, Sequence[str], None] = "7d4b2c9e1f58"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "montador_geracao_ia",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("usuario_id", sa.Uuid(), nullable=False),
        sa.Column("dia", sa.Date(), nullable=False),
        sa.Column("tipo", sa.String(length=20), nullable=False),
        sa.Column("modelo", sa.String(length=60), nullable=False),
        sa.Column("tokens_entrada", sa.Integer(), nullable=False),
        sa.Column("tokens_saida", sa.Integer(), nullable=False),
        sa.Column("resultado", sa.String(length=20), nullable=False),
        sa.Column("plano", sa.JSON(), nullable=True),
        sa.Column(
            "criado_em",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index("ix_montador_geracao_ia_usuario_id", "montador_geracao_ia", ["usuario_id"])
    op.create_index("ix_montador_geracao_ia_dia", "montador_geracao_ia", ["dia"])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index("ix_montador_geracao_ia_dia", table_name="montador_geracao_ia")
    op.drop_index("ix_montador_geracao_ia_usuario_id", table_name="montador_geracao_ia")
    op.drop_table("montador_geracao_ia")
