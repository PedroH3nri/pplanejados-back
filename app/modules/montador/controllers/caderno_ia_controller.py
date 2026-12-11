"""Rotas do caderno do marceneiro: o gerente vê as lições de cada estilo e decide."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Path, status

from app.modules.montador.dtos.geracao_ia import LicaoEstilo
from app.modules.montador.services import caderno_ia as servico
from app.modules.usuarios.models import Usuario
from app.shared.autenticacao import SessaoBanco, exigir
from app.shared.permissoes import Acao

router = APIRouter(prefix="/montador/ia/caderno", tags=["montador"])
Gerente = Annotated[Usuario, Depends(exigir(Acao.CONFIGURAR_IA))]
EstiloId = Annotated[str, Path(min_length=1, max_length=60, pattern=r"^[a-z][a-z0-9-]{0,39}$")]


@router.get("/{estilo_id}")
def caderno(estilo_id: EstiloId, usuario: Gerente, sessao: SessaoBanco) -> list[LicaoEstilo]:
    """Lições do estilo: ativas, candidatas, recusadas e arquivadas."""
    return servico.listar(sessao, usuario.perfil, estilo_id)


@router.post("/licoes/{licao_id}/{decisao}")
def decidir(
    licao_id: int,
    decisao: Literal["aprovar", "recusar", "arquivar"],
    usuario: Gerente,
    sessao: SessaoBanco,
) -> LicaoEstilo:
    """Aprova, recusa ou arquiva uma lição do caderno."""
    try:
        return servico.decidir(sessao, usuario.perfil, licao_id, decisao)
    except servico.LicaoNaoEncontrada as erro:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Lição não encontrada.") from erro
