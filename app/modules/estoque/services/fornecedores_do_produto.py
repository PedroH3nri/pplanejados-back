"""Quem vende cada produto, com o último custo de cada fornecedor."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.estoque.dtos.estoque_dtos import FornecedorDoProduto
from app.modules.estoque.models import ItemNota, NotaEntrada
from app.modules.fornecedores.models import Fornecedor, ProdutoFornecedor


def listar(sessao: Session, produto_id: uuid.UUID) -> list[FornecedorDoProduto]:
    """Fornecedores vinculados ao produto ou que já mandaram nota dele, do menor custo ao maior."""
    compras = _compras_por_fornecedor(sessao, produto_id)
    codigos = dict(
        sessao.execute(
            select(ProdutoFornecedor.fornecedor_id, ProdutoFornecedor.codigo).where(
                ProdutoFornecedor.produto_id == produto_id
            )
        ).all()
    )
    ids = set(codigos) | set(compras)
    if not ids:
        return []
    fornecedores = sessao.scalars(select(Fornecedor).where(Fornecedor.id.in_(ids)))
    linhas = [
        FornecedorDoProduto(
            fornecedor_id=f.id,
            nome_fantasia=f.nome_fantasia,
            cnpj=f.cnpj,
            codigo=codigos.get(f.id),
            ultimo_custo=compras.get(f.id, {}).get("custo"),
            ultima_compra=compras.get(f.id, {}).get("data"),
            notas=compras.get(f.id, {}).get("notas", 0),
            menor_custo=False,
        )
        for f in fornecedores
    ]
    custos = [linha.ultimo_custo for linha in linhas if linha.ultimo_custo is not None]
    if len(custos) > 1:
        menor = min(custos)
        for linha in linhas:
            linha.menor_custo = linha.ultimo_custo == menor
    return sorted(linhas, key=lambda x: (x.ultimo_custo is None, x.ultimo_custo, x.nome_fantasia))


def _compras_por_fornecedor(sessao: Session, produto_id: uuid.UUID) -> dict[uuid.UUID, dict]:
    """Por fornecedor: custo e data da nota mais recente do produto e o total de notas."""
    consulta = (
        select(
            NotaEntrada.fornecedor_id, NotaEntrada.id, NotaEntrada.emissao, ItemNota.custo_unitario
        )
        .join(ItemNota, ItemNota.nota_id == NotaEntrada.id)
        .where(ItemNota.produto_id == produto_id, NotaEntrada.estornada_em.is_(None))
        .order_by(NotaEntrada.emissao, NotaEntrada.criado_em)
    )
    compras: dict[uuid.UUID, dict] = {}
    for fornecedor_id, nota_id, emissao, custo in sessao.execute(consulta):
        atual = compras.setdefault(fornecedor_id, {"notas_ids": set()})
        atual["notas_ids"].add(nota_id)
        atual.update(custo=custo, data=emissao, notas=len(atual["notas_ids"]))
    return compras
