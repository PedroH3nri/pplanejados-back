"""Rota da geração do ambiente com IA (limite diário por usuário; sem chave, o front usa regras)."""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status

from app.modules.empresa.services import ia_service as ia_config
from app.modules.montador.dtos.geracao_ia import PedidoGeracaoIa, RespostaGeracaoIa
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
    """Diz se a IA está configurada e quantas gerações o usuário ainda tem hoje."""
    return {
        "configurada": ia_config.chave_efetiva(sessao)[0] is not None,
        "restantes_hoje": servico.restantes(sessao, usuario.id),
    }


@router.post("")
def gerar(
    dados: PedidoGeracaoIa, usuario: Montador, sessao: SessaoBanco, cliente: ClienteIa
) -> RespostaGeracaoIa:
    """Plano do ambiente feito pela IA; 429 no limite do dia, 503 quando a IA não ajuda."""
    try:
        return servico.gerar(sessao, cliente, usuario.id, dados)
    except servico.LimiteDiario as erro:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, str(erro)) from erro
    except servico.IaIndisponivel as erro:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(erro)) from erro
