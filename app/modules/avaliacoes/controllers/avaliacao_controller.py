"""Rotas das avaliações: abas do app interno, aprovar ou arquivar e o link do cliente."""

import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.modules.avaliacoes.dtos.avaliacao_dtos import (
    AvaliacaoSaida,
    Convite,
    RespostaAvaliacao,
    ResumoAvaliacoes,
)
from app.modules.avaliacoes.models import Avaliacao, SituacaoAvaliacao
from app.modules.avaliacoes.services import avaliacao_service as servico
from app.modules.montagens.services import montagem_service
from app.modules.usuarios.models import Usuario
from app.shared import arquivos
from app.shared.autenticacao import SessaoBanco, exigir, ip_cliente
from app.shared.paginacao import Pagina
from app.shared.permissoes import Acao

router = APIRouter(prefix="/avaliacoes", tags=["avaliacoes"])
Leitor = Annotated[Usuario, Depends(exigir(Acao.VER_SITE))]
Moderador = Annotated[Usuario, Depends(exigir(Acao.GERIR_SITE))]
Token = Annotated[str, Path(pattern=r"^[A-Za-z0-9_-]{32,64}$")]
Limite = Annotated[int, Query(ge=1, le=100)]
Deslocamento = Annotated[int, Query(ge=0)]


@router.get("")
def listar(
    _: Leitor,
    sessao: SessaoBanco,
    situacao: SituacaoAvaliacao = SituacaoAvaliacao.APROVAR,
    limite: Limite = 10,
    deslocamento: Deslocamento = 0,
) -> Pagina[AvaliacaoSaida]:
    """Avaliações de uma aba: para aprovar, aguardando o cliente, publicadas ou arquivadas."""
    itens, total = servico.listar(sessao, situacao, limite, deslocamento)
    return Pagina(itens=[_saida(sessao, a) for a in itens], total=total)


@router.get("/resumo")
def resumo(_: Leitor, sessao: SessaoBanco) -> ResumoAvaliacoes:
    """Quantas avaliações em cada aba e a nota média."""
    return ResumoAvaliacoes(**servico.resumo(sessao))


@router.post("/{avaliacao_id}/aprovar")
def aprovar(
    avaliacao_id: uuid.UUID, usuario: Moderador, sessao: SessaoBanco, request: Request
) -> AvaliacaoSaida:
    """Aprova e publica no site (só se o cliente autorizou)."""
    with _erros(sessao):
        avaliacao = servico.aprovar(sessao, usuario, avaliacao_id, ip_cliente(request))
    return _saida(sessao, avaliacao)


@router.post("/{avaliacao_id}/arquivar")
def arquivar(
    avaliacao_id: uuid.UUID, usuario: Moderador, sessao: SessaoBanco, request: Request
) -> AvaliacaoSaida:
    """Arquiva a avaliação (se estava no site, sai dele)."""
    with _erros(sessao):
        avaliacao = servico.arquivar(sessao, usuario, avaliacao_id, ip_cliente(request))
    return _saida(sessao, avaliacao)


@router.get("/{avaliacao_id}/foto")
def foto(avaliacao_id: uuid.UUID, _: Leitor, sessao: SessaoBanco) -> FileResponse:
    """Primeira foto da montagem avaliada."""
    avaliacao = sessao.get(Avaliacao, avaliacao_id)
    capa = servico.capa(avaliacao) if avaliacao and avaliacao.ativo else None
    if capa is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Foto não encontrada.")
    return arquivos.resposta_imagem(montagem_service.caminho(capa))


@router.get("/link/{token}")
def convite(token: Token, sessao: SessaoBanco) -> Convite:
    """Página do link do cliente: primeiro nome e ambientes (sem login; o token é a chave)."""
    with _erros(sessao):
        avaliacao = servico.convite(sessao, token)
    return Convite(
        primeiro_nome=servico.primeiro_nome(avaliacao.montagem.venda.cliente.nome),
        ambientes=montagem_service.ambientes(avaliacao.montagem),
        expira_em=avaliacao.expira_em,
    )


@router.post("/link/{token}", status_code=status.HTTP_204_NO_CONTENT)
def responder(
    token: Token, dados: RespostaAvaliacao, sessao: SessaoBanco, request: Request
) -> None:
    """Resposta do cliente; o link vale uma vez só."""
    with _erros(sessao):
        servico.responder(sessao, token, dados, ip_cliente(request))


def _saida(sessao: Session, avaliacao: Avaliacao) -> AvaliacaoSaida:
    """Cartão da avaliação com a montagem, o cliente e a foto de capa."""
    montagem = avaliacao.montagem
    capa = servico.capa(avaliacao)
    return AvaliacaoSaida(
        id=avaliacao.id,
        montagem_id=montagem.id,
        montagem=montagem.codigo,
        cliente=montagem.venda.cliente.nome,
        ambientes=montagem_service.ambientes(montagem),
        situacao=avaliacao.situacao.value,
        nota=avaliacao.nota,
        texto=avaliacao.texto,
        nome_publico=avaliacao.nome_publico,
        bairro=avaliacao.bairro,
        autoriza_publicar=avaliacao.autoriza_publicar,
        foto_id=capa.id if capa else None,
        enviado_em=avaliacao.enviado_em,
        expira_em=avaliacao.expira_em,
        envios=avaliacao.envios,
        respondida_em=avaliacao.respondida_em,
        moderada_em=avaliacao.moderada_em,
    )


@contextmanager
def _erros(sessao: Session) -> Iterator[None]:
    """Desfaz a transação e traduz erros das avaliações em respostas HTTP."""
    try:
        yield
    except servico.AvaliacaoNaoEncontrada:
        sessao.rollback()
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Não encontrado.") from None
    except servico.LinkInvalido:
        sessao.rollback()
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "Este link não vale mais. Peça um novo para a loja."
        ) from None
    except servico.OperacaoInvalida as erro:
        sessao.rollback()
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, erro.mensagem) from None
