"""Rotas públicas (site): só leitura dos projetos publicados e das suas fotos."""

import uuid
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from fastapi.responses import FileResponse

from app.modules.montagens.services import montagem_service
from app.modules.portfolio.dtos.portfolio_dtos import ProjetoPublico
from app.modules.portfolio.models import AMBIENTES_PORTFOLIO, ProjetoPortfolio
from app.modules.portfolio.services import portfolio_service as servico
from app.shared import arquivos
from app.shared.autenticacao import SessaoBanco
from app.shared.paginacao import Pagina

router = APIRouter(prefix="/publico/portfolio", tags=["publico"])


@router.get("")
def listar(
    sessao: SessaoBanco,
    ambiente: str | None = None,
    limite: Annotated[int, Query(ge=1, le=50)] = 12,
    deslocamento: Annotated[int, Query(ge=0, le=10_000)] = 0,
) -> Pagina[ProjetoPublico]:
    """Projetos da galeria do site, com filtro opcional por ambiente."""
    if ambiente is not None and ambiente not in AMBIENTES_PORTFOLIO:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Ambiente desconhecido.")
    itens, total = servico.publicados(sessao, ambiente, limite, deslocamento)
    return Pagina(itens=[_publico(p) for p in itens], total=total)


@router.get("/{projeto_id}")
def obter(projeto_id: uuid.UUID, sessao: SessaoBanco) -> ProjetoPublico:
    """Um projeto publicado."""
    try:
        return _publico(servico.publicado(sessao, projeto_id))
    except servico.ProjetoNaoEncontrado:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Não encontrado.") from None


@router.get("/{projeto_id}/fotos/{foto_id}")
def foto(projeto_id: uuid.UUID, foto_id: uuid.UUID, sessao: SessaoBanco) -> FileResponse:
    """Foto escolhida num projeto publicado."""
    try:
        item = servico.foto(servico.publicado(sessao, projeto_id), foto_id)
    except servico.ProjetoNaoEncontrado:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Foto não encontrada.") from None
    return arquivos.resposta_imagem(montagem_service.caminho(item), publica=True)


def _publico(projeto: ProjetoPortfolio) -> ProjetoPublico:
    """Só o que o site mostra: sem cliente, endereço nem montagem."""
    return ProjetoPublico(
        id=projeto.id,
        titulo=projeto.titulo,
        ambiente=projeto.ambiente,
        estilo=projeto.estilo,
        descricao=projeto.descricao,
        fotos=servico.fotos(projeto),
        publicado_em=projeto.publicado_em,
    )
