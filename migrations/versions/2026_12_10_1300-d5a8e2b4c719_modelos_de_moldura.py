"""Modelos de moldura do montador: cadastro como o de puxadores, com os modelos do protótipo.

Revision ID: d5a8e2b4c719
Revises: c4e7a1f9d352
Create Date: 2026-12-10 13:00:00

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "d5a8e2b4c719"
down_revision: Union[str, Sequence[str], None] = "c4e7a1f9d352"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_PADRAO = {
    "larg": 65,
    "prof": 4,
    "perfil": "reto",
    "cantos": "retos",
    "raio": 0,
    "vao": 20,
    "filete": 10,
    "sentido": "vertical",
    "canal": 8,
    "passo": 30,
    "margem": 0,
    "miolo": False,
    "usinagem": 38,
    "pintar": True,
    "ativo": True,
}
# Modelos iniciais do protótipo aprovado (cópia fixa: a migração não depende do código atual).
MOLDURAS = [
    {
        "id": "shaker-65",
        "nome": "Shaker 65",
        "desenho": "quadro",
        "miolo": True,
        "codigo": "MD-SH65",
    },
    {
        "id": "shaker-fino",
        "nome": "Shaker fino 35",
        "desenho": "quadro",
        "larg": 35,
        "perfil": "chanfrado",
        "miolo": True,
        "codigo": "MD-SH35",
    },
    {
        "id": "quadro-duplo",
        "nome": "Quadro duplo com filete",
        "desenho": "duplo",
        "larg": 55,
        "vao": 25,
        "usinagem": 52,
        "codigo": "MD-QD",
    },
    {
        "id": "cantos-redondos",
        "nome": "Quadro de cantos redondos",
        "desenho": "quadro",
        "larg": 60,
        "cantos": "redondos",
        "raio": 60,
        "usinagem": 48,
        "codigo": "MD-CR",
    },
    {
        "id": "arco",
        "nome": "Moldura em arco",
        "desenho": "quadro",
        "larg": 60,
        "cantos": "arco",
        "usinagem": 65,
        "codigo": "MD-ARC",
    },
    {
        "id": "ripado-vertical",
        "nome": "Ripado vertical",
        "desenho": "canais",
        "usinagem": 70,
        "codigo": "MD-RPV",
    },
    {
        "id": "frisos-horizontais",
        "nome": "Frisos horizontais",
        "desenho": "canais",
        "sentido": "horizontal",
        "canal": 6,
        "passo": 120,
        "prof": 3,
        "usinagem": 45,
        "codigo": "MD-FRH",
    },
]


def upgrade() -> None:
    """Upgrade schema."""
    medida = sa.Numeric(precision=8, scale=2)
    tabela = op.create_table(
        "montador_modelo_moldura",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("nome", sa.String(length=80), nullable=False),
        sa.Column("desenho", sa.String(length=10), nullable=False),
        sa.Column("larg", medida, nullable=False),
        sa.Column("prof", medida, nullable=False),
        sa.Column("perfil", sa.String(length=10), nullable=False),
        sa.Column("cantos", sa.String(length=10), nullable=False),
        sa.Column("raio", medida, nullable=False),
        sa.Column("vao", medida, nullable=False),
        sa.Column("filete", medida, nullable=False),
        sa.Column("sentido", sa.String(length=10), nullable=False),
        sa.Column("canal", medida, nullable=False),
        sa.Column("passo", medida, nullable=False),
        sa.Column("margem", medida, nullable=False),
        sa.Column("miolo", sa.Boolean(), nullable=False),
        sa.Column("usinagem", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("pintar", sa.Boolean(), nullable=False),
        sa.Column("codigo", sa.String(length=40), nullable=False),
        sa.Column("ativo", sa.Boolean(), nullable=False),
        sa.Column(
            "atualizado_em",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_montador_modelo_moldura")),
    )
    op.bulk_insert(tabela, [{**_PADRAO, **m} for m in MOLDURAS])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("montador_modelo_moldura")
