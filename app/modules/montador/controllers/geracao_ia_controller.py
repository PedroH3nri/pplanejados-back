"""Rotas da geração com IA: arranjo do cômodo e montagem de cada móvel (sem chave: regras)."""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated, Any

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.modules.empresa.services import ia_service as ia_config
from app.modules.montador.dtos.geracao_ia import (
    PedidoArranjo,
    PedidoComposicao,
    RespostaArranjo,
    RespostaComposicao,
)
from app.modules.montador.services import geracao_ia as servico
from app.modules.usuarios.models import Usuario
from app.shared.autenticacao import SessaoBanco, exigir
from app.shared.permissoes import Acao

router = APIRouter(prefix="/montador/ambientes/gerar-ia", tags=["montador"])
Montador = Annotated[Usuario, Depends(exigir(Acao.USAR_MONTADOR))]


def cliente_ia(sessao: SessaoBanco) -> Any:
    """Cliente do Claude com a chave em uso; None sem chave (o serviço responde 503)."""
    return servico.criar_cliente(sessao)


ClienteIa = Annotated[Any, Depends(cliente_ia)]


@router.get("")
def situacao(usuario: Montador, sessao: SessaoBanco) -> dict[str, bool | int]:
    """Diz se a IA está configurada e quantos pedidos o usuário ainda tem hoje."""
    return {
        "configurada": ia_config.chave_efetiva(sessao)[0] is not None,
        "restantes_hoje": servico.restantes(sessao, usuario.id),
    }


@router.post("/arranjo")
def arranjo(
    dados: PedidoArranjo, usuario: Montador, sessao: SessaoBanco, cliente: ClienteIa
) -> RespostaArranjo:
    """Arranjo do cômodo pela IA; 429 no limite do dia, 503 quando a IA não ajuda."""
    with _erros():
        return servico.gerar_arranjo(sessao, cliente, usuario, dados)


@router.post("/arranjo/iniciar", status_code=status.HTTP_202_ACCEPTED)
def iniciar_arranjo(
    dados: PedidoArranjo, usuario: Montador, sessao: SessaoBanco, cliente: ClienteIa,
    tarefas: BackgroundTasks,
) -> dict[str, int]:  # fmt: skip
    """Começa o arranjo em segundo plano (sem o limite de 60 s do proxy); o front acompanha."""
    with _erros():
        geracao_id = servico.iniciar_arranjo(sessao, cliente, usuario, dados)
    demorado = cliente.with_options(timeout=float(settings.ia_timeout_arranjo))
    tarefas.add_task(_pensar, sessao.get_bind(), demorado, usuario.id, geracao_id, dados)
    return {"geracao_id": geracao_id}


def _pensar(
    motor: Any, cliente: Any, usuario_id: Any, geracao_id: int, dados: PedidoArranjo
) -> None:
    """Tarefa de segundo plano: sessão própria do banco, já que a da requisição fechou."""
    with Session(motor, expire_on_commit=False) as sessao:
        servico.arranjo_em_segundo_plano(sessao, cliente, usuario_id, geracao_id, dados)


@router.get("/{geracao_id}/arranjo")
def acompanhar_arranjo(
    geracao_id: int, usuario: Montador, sessao: SessaoBanco, resposta: Response
) -> RespostaArranjo | dict[str, str]:
    """Arranjo pronto (200), ainda pensando (202) ou falhou (503 com o motivo)."""
    with _erros():
        try:
            return servico.resultado_do_arranjo(sessao, usuario, geracao_id)
        except servico.ArranjoPensando:
            resposta.status_code = status.HTTP_202_ACCEPTED
            return {"estado": "pensando"}


@router.post("/{geracao_id}/moveis/{indice}")
def movel(
    geracao_id: int, indice: int, dados: PedidoComposicao, usuario: Montador,
    sessao: SessaoBanco, cliente: ClienteIa,
) -> RespostaComposicao:  # fmt: skip
    """Monta um móvel do arranjo elemento por elemento; 404 para pedido de outro ou de outro dia."""
    with _erros():
        return servico.compor_movel(sessao, cliente, usuario, geracao_id, indice, dados)


@contextmanager
def _erros() -> Iterator[None]:
    """Traduz os erros do serviço para respostas HTTP."""
    try:
        yield
    except servico.LimiteDiario as erro:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, str(erro)) from erro
    except servico.IaIndisponivel as erro:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(erro)) from erro
    except servico.GeracaoNaoEncontrada as erro:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "Pedido de geração não encontrado."
        ) from erro
