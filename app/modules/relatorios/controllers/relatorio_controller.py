"""Rotas dos relatórios: lista do menu e o relatório com período e vendedor."""

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.modules.relatorios.dtos import RelatorioDisponivel, RelatorioSaida
from app.modules.relatorios.services import relatorio_service as servico
from app.modules.usuarios.models import Usuario
from app.shared.autenticacao import SessaoBanco, exigir
from app.shared.permissoes import Acao

router = APIRouter(prefix="/relatorios", tags=["relatorios"])

Leitor = Annotated[Usuario, Depends(exigir(Acao.VER_RELATORIOS))]


@router.get("", response_model=list[RelatorioDisponivel])
def listar(usuario: Leitor) -> list[RelatorioDisponivel]:
    """Relatórios que o usuário pode abrir."""
    return servico.disponiveis(usuario)


@router.get("/{chave}", response_model=RelatorioSaida)
def abrir(
    chave: str,
    sessao: SessaoBanco,
    usuario: Leitor,
    periodo: Literal["30", "90", "ano"] = "30",
    vendedor_id: Annotated[uuid.UUID | None, Query()] = None,
) -> RelatorioSaida:
    """Relatório pedido, calculado na hora."""
    try:
        return servico.montar(sessao, usuario, chave, periodo, vendedor_id)
    except servico.RelatorioNaoEncontrado as erro:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Relatório não encontrado.") from erro
