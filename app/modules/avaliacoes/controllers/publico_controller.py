"""Rotas públicas (site): só leitura das avaliações aprovadas e autorizadas pelo cliente."""

import uuid
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from fastapi.responses import FileResponse

from app.modules.avaliacoes.dtos.avaliacao_dtos import AvaliacaoPublica
from app.modules.avaliacoes.models import Avaliacao
from app.modules.avaliacoes.services import avaliacao_service as servico
from app.modules.montagens.services import montagem_service
from app.shared import arquivos
from app.shared.autenticacao import SessaoBanco
from app.shared.paginacao import Pagina

router = APIRouter(prefix="/publico/avaliacoes", tags=["publico"])


@router.get("")
def listar(
    sessao: SessaoBanco,
    limite: Annotated[int, Query(ge=1, le=50)] = 12,
    deslocamento: Annotated[int, Query(ge=0, le=10_000)] = 0,
) -> Pagina[AvaliacaoPublica]:
    """Avaliações publicadas no site, das mais novas para as mais antigas."""
    itens, total = servico.publicadas(sessao, limite, deslocamento)
    return Pagina(itens=[_publica(a) for a in itens], total=total)


@router.get("/{avaliacao_id}/foto")
def foto(avaliacao_id: uuid.UUID, sessao: SessaoBanco) -> FileResponse:
    """Foto da montagem de uma avaliação publicada."""
    try:
        capa = servico.capa(servico.publicada(sessao, avaliacao_id))
    except servico.AvaliacaoNaoEncontrada:
        capa = None
    if capa is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Foto não encontrada.")
    return arquivos.resposta_imagem(montagem_service.caminho(capa), publica=True)


def _publica(avaliacao: Avaliacao) -> AvaliacaoPublica:
    """Só o que o cliente autorizou: nome curto, bairro, nota, texto e se tem foto."""
    return AvaliacaoPublica(
        id=avaliacao.id,
        nome=avaliacao.nome_publico or "Cliente",
        bairro=avaliacao.bairro,
        nota=avaliacao.nota or 0,
        texto=avaliacao.texto or "",
        ambientes=montagem_service.ambientes(avaliacao.montagem),
        tem_foto=servico.capa(avaliacao) is not None,
        publicada_em=avaliacao.moderada_em or avaliacao.respondida_em,
    )
