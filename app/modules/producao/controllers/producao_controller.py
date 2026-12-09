"""Rotas da Fábrica: ordens de produção, planos da marcenaria e pedidos da marmoraria."""

import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.modules.montador.services.producao import etapas_producao, etiquetas, plano_montagem
from app.modules.producao.dtos.producao_dtos import (
    MarmorariaSaida,
    OrdemSaida,
    PlanoMovel,
    PlanoOrdem,
    ResumoProducao,
    VendaLiberada,
)
from app.modules.producao.models import (
    ETAPAS_MARMORARIA,
    ETAPAS_ORDEM,
    OrdemProducao,
    PedidoMarmoraria,
)
from app.modules.producao.services import marmoraria_service, ordem_service
from app.modules.usuarios.models import Usuario
from app.shared.autenticacao import SessaoBanco, exigir, ip_cliente
from app.shared.datas import hoje
from app.shared.paginacao import Pagina
from app.shared.permissoes import Acao

router = APIRouter(prefix="/producao", tags=["producao"])
Leitor = Annotated[Usuario, Depends(exigir(Acao.VER_PRODUCAO))]
Gestao = Annotated[Usuario, Depends(exigir(Acao.EDITAR_PRODUCAO))]
Limite = Annotated[int, Query(ge=1, le=100)]
Deslocamento = Annotated[int, Query(ge=0)]


@router.get("/ordens")
def listar(
    usuario: Leitor,
    sessao: SessaoBanco,
    prontas: bool = False,
    limite: Limite = 10,
    deslocamento: Deslocamento = 0,
) -> Pagina[OrdemSaida]:
    """Ordens em produção (entrega mais próxima primeiro) ou prontas para entrega."""
    itens, total = ordem_service.listar(sessao, usuario, not prontas, limite, deslocamento)
    return Pagina(itens=[ordem_saida(o) for o in itens], total=total)


@router.get("/resumo")
def resumo(usuario: Leitor, sessao: SessaoBanco) -> ResumoProducao:
    """Horas na fila, chapas reservadas, chapas a comprar e peças das ordens abertas."""
    return ResumoProducao(**ordem_service.resumo(sessao, usuario))


@router.get("/liberadas")
def liberadas(_: Gestao, sessao: SessaoBanco) -> list[VendaLiberada]:
    """Vendas com a entrada paga que ainda não foram para a marcenaria."""
    return [
        VendaLiberada(
            id=v.id, codigo=v.codigo, cliente=v.cliente.nome, valor=v.valor, criado_em=v.criado_em
        )
        for v in ordem_service.liberadas(sessao)
    ]


@router.post("/ordens", status_code=status.HTTP_201_CREATED)
def enviar(
    venda_id: Annotated[uuid.UUID, Query()], gestor: Gestao, sessao: SessaoBanco, request: Request
) -> OrdemSaida:
    """Envia a venda para a marcenaria: cria a ordem e reserva chapas e retalhos."""
    with _erros(sessao):
        ordem = ordem_service.enviar(sessao, gestor, venda_id, ip_cliente(request))
    return ordem_saida(ordem)


@router.get("/ordens/{ordem_id}")
def obter(ordem_id: uuid.UUID, usuario: Leitor, sessao: SessaoBanco) -> OrdemSaida:
    """Uma ordem de produção."""
    with _erros(sessao):
        return ordem_saida(ordem_service.obter(sessao, ordem_id, usuario=usuario))


@router.get("/ordens/{ordem_id}/plano")
def plano(ordem_id: uuid.UUID, usuario: Leitor, sessao: SessaoBanco) -> PlanoOrdem:
    """Plano de corte, ferragens, etiquetas e plano de montagem de cada móvel, sem custos."""
    with _erros(sessao):
        ordem = ordem_service.obter(sessao, ordem_id, usuario=usuario)
    moveis = [
        PlanoMovel(
            item=movel["item"],
            nome=movel["nome"],
            ambiente=movel["ambiente"],
            quantidade=movel["quantidade"],
            projeto=pedido.projeto,
            pecas=calc.pecas,
            plano=calc.plano,
            ferragens=calc.ferragens,
            etapas=etapas_producao(pedido.projeto, calc),
            etiquetas=etiquetas(pedido.projeto, calc),
            montagem=plano_montagem(pedido.projeto, calc),
        )
        for movel, pedido, calc in ordem_service.calculos(ordem)
    ]
    return PlanoOrdem(codigo=ordem.codigo, moveis=moveis)


@router.post("/ordens/{ordem_id}/avancar")
def avancar(
    ordem_id: uuid.UUID, gestor: Gestao, sessao: SessaoBanco, request: Request
) -> OrdemSaida:
    """Conclui a etapa atual; ao concluir o corte dá baixa nas chapas e guarda os retalhos."""
    with _erros(sessao):
        ordem = ordem_service.avancar(sessao, gestor, ordem_id, ip_cliente(request))
    return ordem_saida(ordem)


@router.get("/marmoraria")
def listar_marmoraria(
    usuario: Leitor,
    sessao: SessaoBanco,
    instalados: bool = False,
    limite: Limite = 10,
    deslocamento: Deslocamento = 0,
) -> Pagina[MarmorariaSaida]:
    """Pedidos de tampo à marmoraria parceira, em andamento ou já instalados."""
    itens, total = marmoraria_service.listar(sessao, usuario, not instalados, limite, deslocamento)
    return Pagina(itens=[marmoraria_saida(p) for p in itens], total=total)


@router.post("/marmoraria/{pedido_id}/avancar")
def avancar_marmoraria(
    pedido_id: uuid.UUID, gestor: Gestao, sessao: SessaoBanco, request: Request
) -> MarmorariaSaida:
    """Passa o tampo para a etapa seguinte (gabarito, produção, instalação, instalado)."""
    with _erros(sessao):
        pedido = marmoraria_service.avancar(sessao, gestor, pedido_id, ip_cliente(request))
    return marmoraria_saida(pedido)


def ordem_saida(ordem: OrdemProducao) -> OrdemSaida:
    """Cartão da ordem com nomes das etapas, reservas pendentes e atraso."""
    pendentes = [r for r in ordem.reservas if not r.baixada_em]
    pronta = ordem.etapa >= len(ETAPAS_ORDEM) - 1
    return OrdemSaida(
        id=ordem.id,
        codigo=ordem.codigo,
        venda_id=ordem.venda_id,
        venda=ordem.venda.codigo,
        cliente=ordem.venda.cliente.nome,
        vendedor=ordem.venda.vendedor.nome,
        etapa=ordem.etapa,
        etapa_nome=ETAPAS_ORDEM[ordem.etapa],
        proxima_etapa=None if pronta else ETAPAS_ORDEM[ordem.etapa + 1],
        horas=ordem.horas,
        pecas=ordem.pecas,
        entrega_prevista=ordem.entrega_prevista,
        atrasada=not pronta and ordem.entrega_prevista < hoje(),
        chapas_reservadas=int(sum(r.quantidade for r in pendentes if r.produto_id)),
        retalhos_reservados=sum(1 for r in pendentes if r.retalho_id),
        moveis=ordem.moveis,
        a_comprar=ordem.a_comprar,
        marmoraria=len(ordem.marmoraria),
        criado_em=ordem.criado_em,
        concluida_em=ordem.concluida_em,
    )


def marmoraria_saida(pedido: PedidoMarmoraria) -> MarmorariaSaida:
    """Pedido da marmoraria com o código da ordem, o cliente e os nomes das etapas."""
    instalado = pedido.etapa >= len(ETAPAS_MARMORARIA) - 1
    return MarmorariaSaida(
        id=pedido.id,
        codigo=pedido.codigo,
        ordem=pedido.ordem.codigo,
        cliente=pedido.ordem.venda.cliente.nome,
        titulo=pedido.titulo,
        quantidade=pedido.quantidade,
        etapa=pedido.etapa,
        etapa_nome=ETAPAS_MARMORARIA[pedido.etapa],
        proxima_etapa=None if instalado else ETAPAS_MARMORARIA[pedido.etapa + 1],
        pedido=pedido.pedido,
        criado_em=pedido.criado_em,
        instalado_em=pedido.instalado_em,
    )


@contextmanager
def _erros(sessao: Session) -> Iterator[None]:
    """Desfaz a transação e traduz erros da produção em respostas HTTP."""
    try:
        yield
    except ordem_service.OrdemNaoEncontrada:
        sessao.rollback()
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Não encontrado.") from None
    except ordem_service.OperacaoInvalida as erro:
        sessao.rollback()
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, erro.mensagem) from None
