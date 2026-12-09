"""Rota do painel: cada usuário recebe só os blocos que as ações dele liberam."""

from fastapi import APIRouter

from app.modules.painel.dtos.painel_dtos import PainelSaida
from app.modules.painel.services import painel_service as servico
from app.shared.autenticacao import SessaoBanco, UsuarioLogado

router = APIRouter(prefix="/painel", tags=["painel"])


@router.get("", response_model=PainelSaida)
def painel(usuario: UsuarioLogado, sessao: SessaoBanco) -> PainelSaida:
    """Números do mês, funil, financeiro, produção, alertas e agenda da semana."""
    return servico.montar(sessao, usuario)
