"""Ajustes da empresa: unidade de medida, lembrete padrão da agenda e meta do mês.

Revision ID: 3b7c1e9d2a40
Revises: d69fdd04bbcd
Create Date: 2026-12-09 04:45:00

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "3b7c1e9d2a40"
down_revision: Union[str, Sequence[str], None] = "d69fdd04bbcd"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    with op.batch_alter_table("configuracao_empresa") as tabela:
        tabela.add_column(
            sa.Column("unidade_medida", sa.String(length=2), server_default="mm", nullable=False)
        )
        tabela.add_column(
            sa.Column("lembrete_agenda_min", sa.Integer(), server_default="60", nullable=True)
        )
        tabela.add_column(sa.Column("meta_mensal", sa.Numeric(12, 2), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table("configuracao_empresa") as tabela:
        tabela.drop_column("meta_mensal")
        tabela.drop_column("lembrete_agenda_min")
        tabela.drop_column("unidade_medida")
