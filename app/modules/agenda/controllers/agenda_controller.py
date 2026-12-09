"""Rotas da agenda da equipe: período, visitas, situação, relato e orçamentos ligados."""

import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.modules.agenda.dtos.agenda_dtos import (
    AgendaSaida,
    Relato,
    VisitaCriar,
    VisitaDetalhe,
    VisitaRemarcar,
)
from app.modules.agenda.models import Visita
from app.modules.agenda.services import agenda_service as servico
from app.modules.clientes.services.cliente_service import ClienteNaoEncontrado
from app.modules.usuarios.models import Usuario
from app.shared.autenticacao import SessaoBanco, exigir, ip_cliente
from app.shared.permissoes import Acao

router = APIRouter(prefix="/agenda", tags=["agenda"])
Leitor = Annotated[Usuario, Depends(exigir(Acao.VER_AGENDA))]
Agendador = Annotated[Usuario, Depends(exigir(Acao.AGENDAR))]


@router.get("")
def periodo(de: date, ate: date, usuario: Leitor, sessao: SessaoBanco) -> AgendaSaida:
    """Pessoas, visitas e montagens do período (até 42 dias)."""
    with _erros(sessao):
        return AgendaSaida(**servico.periodo(sessao, usuario, de, ate))


@router.post("/visitas", status_code=status.HTTP_201_CREATED)
def criar(
    dados: VisitaCriar, usuario: Agendador, sessao: SessaoBanco, request: Request
) -> VisitaDetalhe:
    """Marca uma visita."""
    with _erros(sessao):
        visita = servico.criar(sessao, usuario, dados, ip_cliente(request))
    return _detalhe(sessao, visita, usuario)


@router.get("/visitas/{visita_id}")
def obter(visita_id: uuid.UUID, usuario: Leitor, sessao: SessaoBanco) -> VisitaDetalhe:
    """Janela da visita."""
    with _erros(sessao):
        return _detalhe(sessao, servico.obter(sessao, usuario, visita_id), usuario)


@router.patch("/visitas/{visita_id}")
def remarcar(
    visita_id: uuid.UUID,
    dados: VisitaRemarcar,
    usuario: Leitor,
    sessao: SessaoBanco,
    request: Request,
) -> VisitaDetalhe:
    """Muda horário, duração, responsável ou lembrete."""
    with _erros(sessao):
        visita = servico.remarcar(sessao, usuario, visita_id, dados, ip_cliente(request))
    return _detalhe(sessao, visita, usuario)


@router.post("/visitas/{visita_id}/confirmar")
def confirmar(
    visita_id: uuid.UUID, usuario: Leitor, sessao: SessaoBanco, request: Request
) -> VisitaDetalhe:
    """Cliente confirmou."""
    with _erros(sessao):
        visita = servico.confirmar(sessao, usuario, visita_id, ip_cliente(request))
    return _detalhe(sessao, visita, usuario)


@router.post("/visitas/{visita_id}/feita")
def concluir(
    visita_id: uuid.UUID, dados: Relato, usuario: Leitor, sessao: SessaoBanco, request: Request
) -> VisitaDetalhe:
    """Marca como feita, com o relato."""
    with _erros(sessao):
        visita = servico.concluir(sessao, usuario, visita_id, dados.relato, ip_cliente(request))
    return _detalhe(sessao, visita, usuario)


@router.post("/visitas/{visita_id}/faltou")
def faltou(
    visita_id: uuid.UUID, usuario: Leitor, sessao: SessaoBanco, request: Request
) -> VisitaDetalhe:
    """Cliente não compareceu."""
    with _erros(sessao):
        visita = servico.faltou(sessao, usuario, visita_id, ip_cliente(request))
    return _detalhe(sessao, visita, usuario)


@router.post("/visitas/{visita_id}/cancelar")
def cancelar(
    visita_id: uuid.UUID, usuario: Leitor, sessao: SessaoBanco, request: Request
) -> VisitaDetalhe:
    """Tira a visita da agenda."""
    with _erros(sessao):
        visita = servico.cancelar(sessao, usuario, visita_id, ip_cliente(request))
    return _detalhe(sessao, visita, usuario)


@router.delete("/visitas/{visita_id}/orcamentos/{orcamento_id}", status_code=204)
def desligar(
    visita_id: uuid.UUID,
    orcamento_id: uuid.UUID,
    usuario: Leitor,
    sessao: SessaoBanco,
    request: Request,
) -> Response:
    """O orçamento não é desta visita."""
    with _erros(sessao):
        servico.desligar(sessao, usuario, visita_id, orcamento_id, ip_cliente(request))
    return Response(status_code=204)


def _detalhe(sessao: Session, visita: Visita, usuario: Usuario) -> VisitaDetalhe:
    """Visita com endereço, relato, conversa do WhatsApp e o que foi feito nela."""
    return VisitaDetalhe(
        **servico.cartao(visita, usuario),
        endereco_id=visita.endereco_id,
        endereco=servico.texto_endereco(visita),
        lembrete_min=visita.lembrete_min,
        relato=visita.relato,
        encerrada_em=visita.encerrada_em,
        whatsapp=servico.whatsapp(visita),
        pode_editar=servico.pode_editar(visita, usuario),
        ligados=servico.ligados(sessao, visita),
    )


@contextmanager
def _erros(sessao: Session) -> Iterator[None]:
    """Desfaz a transação e traduz erros da agenda em respostas HTTP."""
    try:
        yield
    except (servico.VisitaNaoEncontrada, ClienteNaoEncontrado):
        sessao.rollback()
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Não encontrado.") from None
    except servico.SemPermissao:
        sessao.rollback()
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Só o gerente marca visita para outra pessoa."
        ) from None
    except servico.Conflito as erro:
        sessao.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, erro.mensagem) from None
    except servico.DadosInvalidos as erro:
        sessao.rollback()
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, erro.mensagem) from None
