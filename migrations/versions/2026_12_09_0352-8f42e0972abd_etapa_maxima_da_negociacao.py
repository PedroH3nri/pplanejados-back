"""Etapa mais avançada que cada negociação alcançou (funil de conversão do painel).

Revision ID: 8f42e0972abd
Revises: bf000a1547fe
Create Date: 2026-12-09 03:52:07.606041

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "8f42e0972abd"
down_revision: Union[str, Sequence[str], None] = "bf000a1547fe"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ORDEM = {"possivel_cliente": 0, "medicao": 1, "projeto_3d": 2, "proposta_enviada": 3, "ganho": 4}


def upgrade() -> None:
    """Cria a coluna e preenche pela etapa atual e pelo histórico da auditoria."""
    op.add_column(
        "negociacao",
        sa.Column("etapa_maxima", sa.Integer(), server_default="0", nullable=False),
    )
    _preencher()


def downgrade() -> None:
    """Remove a coluna."""
    op.drop_column("negociacao", "etapa_maxima")


def _preencher() -> None:
    """Maior posição entre a etapa atual e as etapas registradas na auditoria."""
    conexao = op.get_bind()
    negociacao = sa.table(
        "negociacao",
        sa.column("id", sa.Uuid()),
        sa.column("etapa", sa.String()),
        sa.column("etapa_maxima", sa.Integer()),
    )
    auditoria = sa.table(
        "auditoria",
        sa.column("entidade", sa.String()),
        sa.column("entidade_id", sa.Uuid()),
        sa.column("acao", sa.String()),
        sa.column("antes", sa.JSON()),
        sa.column("depois", sa.JSON()),
    )
    maxima = {
        i: ORDEM.get(e, 0)
        for i, e in conexao.execute(sa.select(negociacao.c.id, negociacao.c.etapa))
    }
    historico = conexao.execute(
        sa.select(auditoria.c.entidade_id, auditoria.c.antes, auditoria.c.depois).where(
            auditoria.c.entidade == "negociacao", auditoria.c.acao == "mudar_etapa"
        )
    )
    for entidade_id, antes, depois in historico:
        for registro in (antes, depois):
            etapa = (registro or {}).get("etapa")
            if entidade_id in maxima and etapa in ORDEM:
                maxima[entidade_id] = max(maxima[entidade_id], ORDEM[etapa])
    for entidade_id, posicao in maxima.items():
        if posicao:
            conexao.execute(
                negociacao.update()
                .where(negociacao.c.id == entidade_id)
                .values(etapa_maxima=posicao)
            )
