"""Rotas da geração com IA: arranjo do cômodo e montagem de cada móvel (sem chave: regras)."""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status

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
