"""Chapas do estoque no formato que o plano de corte do montador usa."""

import math

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.catalogo.models import Produto, Unidade
from app.modules.estoque.models import Retalho, SituacaoRetalho
from app.modules.montador.dtos.calculo import ItemEstoque


def chapas(sessao: Session) -> list[ItemEstoque]:
    """Chapas inteiras livres e retalhos livres, no formato do plano de corte do montador."""
    return chapas_inteiras(sessao) + retalhos_livres(sessao)


def retalhos_livres(sessao: Session) -> list[ItemEstoque]:
    """Retalhos livres (o plano de corte usa antes de abrir chapa nova)."""
    retalhos = sessao.scalars(
        select(Retalho)
        .where(Retalho.ativo.is_(True), Retalho.situacao == SituacaoRetalho.LIVRE)
        .order_by(Retalho.codigo)
    )
    return [
        ItemEstoque(
            id=f"r{r.id.hex}",
            tipo="retalho",
            mat=r.material,
            esp=float(r.espessura),
            tex=r.textura_id,
            L=r.largura,
            A=r.altura,
            qtd=1,
            local=f"{r.codigo} {r.local}".strip(),
        )
        for r in retalhos
    ]


def chapas_inteiras(sessao: Session) -> list[ItemEstoque]:
    """Chapas inteiras livres (saldo menos reservado) com material, espessura e tamanho."""
    produtos = sessao.scalars(
        select(Produto)
        .where(
            Produto.ativo.is_(True),
            Produto.unidade == Unidade.CHAPA,
            Produto.material_chapa.is_not(None),
            Produto.espessura.is_not(None),
            Produto.chapa_largura.is_not(None),
            Produto.chapa_altura.is_not(None),
        )
        .order_by(Produto.codigo)
    )
    return [
        ItemEstoque(
            id=f"p{produto.id.hex}",
            tipo="chapa",
            mat=produto.material_chapa,
            esp=float(produto.espessura),
            tex=produto.textura_id or "padrao",
            L=produto.chapa_largura,
            A=produto.chapa_altura,
            qtd=min(math.floor(produto.livre), 1000),
            local=produto.codigo,
        )
        for produto in produtos
        if produto.livre >= 1
    ]
