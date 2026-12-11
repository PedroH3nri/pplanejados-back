"""Caderno do marceneiro por estilo: lições que a crítica da IA propõe a cada geração.

Revision ID: f7c1a4d6e931
Revises: e6b9f3c5d820
Create Date: 2026-12-11 03:00:00

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "f7c1a4d6e931"
down_revision: Union[str, Sequence[str], None] = "e6b9f3c5d820"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "montador_licao_estilo",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("estilo_id", sa.String(length=60), nullable=False),
        sa.Column("texto", sa.String(length=240), nullable=False),
        sa.Column("estado", sa.String(length=12), nullable=False),
        sa.Column("vezes", sa.Integer(), nullable=False),
        sa.Column("geracoes", sa.JSON(), nullable=False),
        sa.Column(
            "criado_em", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column(
            "mudou_em", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_montador_licao_estilo")),
    )
    op.create_index(
        op.f("ix_montador_licao_estilo_estilo_id"), "montador_licao_estilo", ["estilo_id"]
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f("ix_montador_licao_estilo_estilo_id"), table_name="montador_licao_estilo")
    op.drop_table("montador_licao_estilo")
