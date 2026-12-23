"""Rotas de compras (Inventário > Sugestões de compra e Pedidos de compra)."""

import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.modules.compras.dtos.compras_dtos import (
    ComprasDoFornecedor,
    Encerramento,
    GrupoSugestao,
    ItemPedidoSaida,
    NovaEntrega,
    PedidoCompraCriar,
    PedidoCompraSaida,
    ResumoCompras,
    Situacao,
)
from app.modules.compras.models import PedidoCompra
from app.modules.compras.services import compras_service as servico
from app.modules.compras.services.compras_service import PedidoComSituacao
from app.modules.usuarios.models import Usuario
from app.shared.autenticacao import SessaoBanco, exigir, ip_cliente
from app.shared.paginacao import Pagina
from app.shared.permissoes import Acao

router = APIRouter(prefix="/compras", tags=["compras"])
Leitor = Annotated[Usuario, Depends(exigir(Acao.VER_INVENTARIO))]
Gestao = Annotated[Usuario, Depends(exigir(Acao.EDITAR_INVENTARIO))]


@router.get("/pedidos")
def listar(
    _: Leitor,
    sessao: SessaoBanco,
    fornecedor_id: uuid.UUID | None = None,
    situacao: Situacao | None = None,
    busca: Annotated[str | None, Query(max_length=100)] = None,
    limite: Annotated[int, Query(ge=1, le=100)] = 10,
    deslocamento: Annotated[int, Query(ge=0)] = 0,
) -> Pagina[PedidoCompraSaida]:
    """Pedidos de compra com a situação de cada um, por fornecedor, situação ou busca."""
    pedidos = servico.listar(sessao, fornecedor_id, situacao, busca)
    pagina = pedidos[deslocamento : deslocamento + limite]
    return Pagina(itens=[pedido_saida(p) for p in pagina], total=len(pedidos))


@router.get("/resumo")
def resumo(_: Leitor, sessao: SessaoBanco) -> ResumoCompras:
    """A caminho, próxima entrega, atrasados e recebidos no mês."""
    return servico.resumo(sessao)


@router.get("/sugestoes")
def sugestoes(_: Leitor, sessao: SessaoBanco) -> list[GrupoSugestao]:
    """Produtos abaixo do mínimo, por fornecedor, com a quantidade sugerida."""
    return [
        GrupoSugestao.model_validate(g, from_attributes=True) for g in servico.sugestoes(sessao)
    ]


@router.get("/fornecedores")
def compras_por_fornecedor(_: Leitor, sessao: SessaoBanco) -> list[ComprasDoFornecedor]:
    """Comprado no ano, última nota e pedidos em aberto de cada fornecedor."""
    return servico.compras_por_fornecedor(sessao)


@router.get("/pedidos/{pedido_id}")
def obter(pedido_id: uuid.UUID, _: Leitor, sessao: SessaoBanco) -> PedidoCompraSaida:
    """Um pedido com o que já chegou de cada item."""
    with _erros(sessao):
        return _saida(sessao, servico.obter(sessao, pedido_id))


@router.post("/pedidos", status_code=status.HTTP_201_CREATED)
def criar(
    dados: PedidoCompraCriar, gestor: Gestao, sessao: SessaoBanco, request: Request
) -> PedidoCompraSaida:
    """Registra um pedido feito ao fornecedor."""
    with _erros(sessao):
        pedido = servico.criar(sessao, gestor, dados, ip_cliente(request))
    return _saida(sessao, pedido)


@router.post("/pedidos/{pedido_id}/entrega")
def mudar_entrega(
    pedido_id: uuid.UUID,
    dados: NovaEntrega,
    gestor: Gestao,
    sessao: SessaoBanco,
    request: Request,
) -> PedidoCompraSaida:
    """Muda a entrega prevista, sempre com motivo."""
    with _erros(sessao):
        pedido = servico.mudar_entrega(sessao, gestor, pedido_id, dados, ip_cliente(request))
    return _saida(sessao, pedido)


@router.post("/pedidos/{pedido_id}/encerramento")
def encerrar(
    pedido_id: uuid.UUID,
    dados: Encerramento,
    gestor: Gestao,
    sessao: SessaoBanco,
    request: Request,
) -> PedidoCompraSaida:
    """Cancela o pedido ou o que falta receber dele."""
    with _erros(sessao):
        pedido = servico.encerrar(sessao, gestor, pedido_id, dados.motivo, ip_cliente(request))
    return _saida(sessao, pedido)


def _saida(sessao: Session, pedido: PedidoCompra) -> PedidoCompraSaida:
    """Pedido recém-lido com a situação de hoje."""
    return pedido_saida(servico.com_situacao(sessao, pedido))


def pedido_saida(dados: PedidoComSituacao) -> PedidoCompraSaida:
    """Pedido com situação, recebido por item e data da última nota."""
    pedido = dados.pedido
    itens = [
        ItemPedidoSaida(
            produto=i.produto,
            quantidade=i.quantidade,
            recebido=r,
            custo_previsto=i.custo_previsto,
        )
        for i, r in zip(pedido.itens, dados.recebidos, strict=True)
    ]
    campos = {c: getattr(pedido, c) for c in PedidoCompraSaida.model_fields if hasattr(pedido, c)}
    return PedidoCompraSaida.model_validate(
        {
            **campos,
            "situacao": dados.situacao,
            "recebido_em": dados.ultima_nota_em,
            "quantidade_total": sum((i.quantidade for i in pedido.itens), start=0),
            "itens": itens,
        },
        from_attributes=True,
    )


@contextmanager
def _erros(sessao: Session) -> Iterator[None]:
    """Desfaz a transação e traduz erros de compras em respostas HTTP."""
    try:
        yield
    except servico.PedidoNaoEncontrado:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Pedido de compra não encontrado.") from None
    except servico.OperacaoInvalida as erro:
        sessao.rollback()
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, erro.mensagem) from None
