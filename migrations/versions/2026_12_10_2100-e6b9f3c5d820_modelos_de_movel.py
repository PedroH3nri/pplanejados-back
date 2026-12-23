"""Modelos de móvel do montador: regras do móvel guardadas no banco, para toda a empresa.

Revision ID: e6b9f3c5d820
Revises: d5a8e2b4c719
Create Date: 2026-12-10 21:00:00

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "e6b9f3c5d820"
down_revision: Union[str, Sequence[str], None] = "d5a8e2b4c719"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    medida = sa.Numeric(precision=10, scale=2)
    op.create_table(
        "montador_modelo_movel",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("nome", sa.String(length=80), nullable=False),
        sa.Column("largura", medida, nullable=False),
        sa.Column("altura", medida, nullable=False),
        sa.Column("profundidade", medida, nullable=False),
        sa.Column("dados", sa.JSON(), nullable=False),
        sa.Column("ativo", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("autor", sa.String(length=80), nullable=False),
        sa.Column(
            "criado_em",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_montador_modelo_movel")),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("montador_modelo_movel")
