"""Planta do cômodo: paredes, aberturas, pilares, pontos e detalhes em JSON.

Revision ID: 5c2e8a1f7b31
Revises: 3b7c1e9d2a40
Create Date: 2026-12-09 15:00:00

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "5c2e8a1f7b31"
down_revision: Union[str, Sequence[str], None] = "3b7c1e9d2a40"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    with op.batch_alter_table("comodo_orcamento") as tabela:
        tabela.add_column(sa.Column("planta", sa.JSON(), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table("comodo_orcamento") as tabela:
        tabela.drop_column("planta")
