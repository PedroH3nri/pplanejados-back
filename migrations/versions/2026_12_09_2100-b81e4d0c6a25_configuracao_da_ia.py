"""Configuração da IA nos Ajustes: chave cifrada, modelo e limite por dia.

Revision ID: b81e4d0c6a25
Revises: 9a3f6c1d2e74
Create Date: 2026-12-09 21:00:00

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "b81e4d0c6a25"
down_revision: Union[str, Sequence[str], None] = "9a3f6c1d2e74"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "configuracao_ia",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "criado_em", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "atualizado_em",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("criado_por", sa.Uuid(), nullable=True),
        sa.Column("ativo", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("chave_cifrada", sa.Text(), nullable=True),
        sa.Column("chave_final", sa.String(length=4), nullable=True),
        sa.Column("chave_por", sa.Uuid(), nullable=True),
        sa.Column("chave_em", sa.DateTime(timezone=True), nullable=True),
        sa.Column("modelo", sa.String(length=60), nullable=True),
        sa.Column("limite_dia", sa.Integer(), nullable=True),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("configuracao_ia")
