"""Imagens do modo render do montador na folha da proposta (por item do orçamento).

Revision ID: a8d2c5e7f041
Revises: f7c1a4d6e931
Create Date: 2026-12-16 18:00:00

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "a8d2c5e7f041"
down_revision: Union[str, Sequence[str], None] = "f7c1a4d6e931"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "montador_render",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("orcamento", sa.String(length=20), nullable=False),
        sa.Column("item", sa.Integer(), nullable=False),
        sa.Column("imagem", sa.Text(), nullable=False),
        sa.Column("luz", sa.String(length=10), nullable=False),
        sa.Column("legenda", sa.String(length=120), nullable=False),
        sa.Column("autor", sa.String(length=80), nullable=False),
        sa.Column(
            "criado_em", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_montador_render")),
    )
    op.create_index(
        op.f("ix_montador_render_orcamento"), "montador_render", ["orcamento"], unique=False
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f("ix_montador_render_orcamento"), table_name="montador_render")
    op.drop_table("montador_render")
