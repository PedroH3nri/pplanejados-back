"""Rotas do cartão Inteligência artificial dos Ajustes: só o gerente vê e muda."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.core.cifra import CifraIndisponivel
from app.modules.empresa.dtos.empresa_dtos import (
    ChaveIaEntrada,
    ModeloIaSaida,
    ParametrosIaEntrada,
    SituacaoIaSaida,
)
from app.modules.empresa.services import ia_service as servico
from app.modules.usuarios.models import Usuario
from app.shared.autenticacao import SessaoBanco, exigir, ip_cliente
from app.shared.permissoes import Acao

router = APIRouter(prefix="/empresa/ia", tags=["empresa"])
Gerente = Annotated[Usuario, Depends(exigir(Acao.CONFIGURAR_IA))]


@router.get("")
def situacao(_: Gerente, sessao: SessaoBanco) -> SituacaoIaSaida:
    """Origem da chave em uso, final, modelo, limite e uso de hoje."""
    dados = servico.situacao(sessao)
    sessao.commit()
    return SituacaoIaSaida(**dados)


@router.get("/modelos")
def modelos(_: Gerente, sessao: SessaoBanco) -> list[ModeloIaSaida]:
    """Modelos que a chave em uso pode chamar (ou a lista conhecida, sem chave)."""
    lista = servico.modelos(sessao)
    sessao.commit()
    return [ModeloIaSaida(id=i, nome=n) for i, n in lista]


@router.put("/chave")
def trocar_chave(
    dados: ChaveIaEntrada, gerente: Gerente, sessao: SessaoBanco, request: Request
) -> SituacaoIaSaida:
    """Testa e guarda a chave nova; 400 se a Anthropic recusar, 503 sem cifra ou fora do ar."""
    try:
        servico.salvar_chave(sessao, gerente, dados.chave, ip_cliente(request))
    except servico.ChaveRecusada as erro:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(erro)) from erro
    except (servico.AnthropicForaDoAr, CifraIndisponivel) as erro:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(erro)) from erro
    return SituacaoIaSaida(**servico.situacao(sessao))


@router.delete("/chave")
def remover_chave(gerente: Gerente, sessao: SessaoBanco, request: Request) -> SituacaoIaSaida:
    """Tira a chave do app; a IA volta para a chave do servidor ou desliga."""
    servico.remover_chave(sessao, gerente, ip_cliente(request))
    return SituacaoIaSaida(**servico.situacao(sessao))


@router.put("")
def salvar(
    dados: ParametrosIaEntrada, gerente: Gerente, sessao: SessaoBanco, request: Request
) -> SituacaoIaSaida:
    """Grava modelo e limite por pessoa por dia."""
    servico.salvar_parametros(sessao, gerente, dados.modelo, dados.limite_dia, ip_cliente(request))
    return SituacaoIaSaida(**servico.situacao(sessao))
