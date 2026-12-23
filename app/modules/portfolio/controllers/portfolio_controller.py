"""Rotas do portfólio do site no app interno: projetos, fotos, publicar e tirar do site."""

import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.modules.montagens.dtos.montagem_dtos import FotoMontagemSaida, MontagemConcluida
from app.modules.montagens.models import ENTREGUE
from app.modules.montagens.services import montagem_service
from app.modules.portfolio.dtos.portfolio_dtos import (
    DadosProjeto,
    NovoProjeto,
    OpcoesPortfolio,
    ProjetoSaida,
)
from app.modules.portfolio.models import AMBIENTES_PORTFOLIO, ESTILOS_PORTFOLIO, ProjetoPortfolio
from app.modules.portfolio.services import portfolio_service as servico
from app.modules.usuarios.models import Usuario
from app.shared import arquivos
from app.shared.autenticacao import SessaoBanco, exigir, ip_cliente
from app.shared.paginacao import Pagina
from app.shared.permissoes import Acao

router = APIRouter(prefix="/portfolio", tags=["portfolio"])
Leitor = Annotated[Usuario, Depends(exigir(Acao.VER_SITE))]
Gestor = Annotated[Usuario, Depends(exigir(Acao.GERIR_SITE))]


@router.get("")
def listar(
    _: Leitor,
    sessao: SessaoBanco,
    limite: Annotated[int, Query(ge=1, le=100)] = 12,
    deslocamento: Annotated[int, Query(ge=0)] = 0,
) -> Pagina[ProjetoSaida]:
    """Projetos do portfólio, publicados e rascunhos."""
    itens, total = servico.listar(sessao, limite, deslocamento)
    return Pagina(itens=[_saida(p) for p in itens], total=total)


@router.get("/opcoes")
def opcoes(_: Gestor, sessao: SessaoBanco) -> OpcoesPortfolio:
    """Ambientes, estilos e montagens entregues (com fotos) para criar projeto."""
    montagens = [
        MontagemConcluida(
            id=m.id,
            codigo=m.codigo,
            cliente=m.venda.cliente.nome,
            ambientes=montagem_service.ambientes(m),
            fotos=[FotoMontagemSaida.model_validate(f) for f in montagem_service.fotos(m)],
        )
        for m in montagem_service.concluidas(sessao)
    ]
    return OpcoesPortfolio(
        ambientes=list(AMBIENTES_PORTFOLIO), estilos=list(ESTILOS_PORTFOLIO), montagens=montagens
    )


@router.post("", status_code=status.HTTP_201_CREATED)
def criar(
    dados: NovoProjeto, usuario: Gestor, sessao: SessaoBanco, request: Request
) -> ProjetoSaida:
    """Novo projeto (rascunho) a partir de uma montagem entregue."""
    with _erros(sessao):
        return _saida(servico.criar(sessao, usuario, dados, ip_cliente(request)))


@router.put("/{projeto_id}")
def atualizar(
    projeto_id: uuid.UUID,
    dados: DadosProjeto,
    usuario: Gestor,
    sessao: SessaoBanco,
    request: Request,
) -> ProjetoSaida:
    """Troca título, ambiente, estilo, descrição e fotos."""
    with _erros(sessao):
        return _saida(servico.atualizar(sessao, usuario, projeto_id, dados, ip_cliente(request)))


@router.post("/{projeto_id}/publicar")
def publicar(
    projeto_id: uuid.UUID, usuario: Gestor, sessao: SessaoBanco, request: Request
) -> ProjetoSaida:
    """Coloca o projeto na galeria do site."""
    with _erros(sessao):
        projeto = servico.publicar(sessao, usuario, projeto_id, True, ip_cliente(request))
    return _saida(projeto)


@router.post("/{projeto_id}/tirar")
def tirar(
    projeto_id: uuid.UUID, usuario: Gestor, sessao: SessaoBanco, request: Request
) -> ProjetoSaida:
    """Tira o projeto do site (volta a rascunho)."""
    with _erros(sessao):
        projeto = servico.publicar(sessao, usuario, projeto_id, False, ip_cliente(request))
    return _saida(projeto)


@router.get("/montagens/{montagem_id}/fotos/{foto_id}")
def foto(
    montagem_id: uuid.UUID, foto_id: uuid.UUID, _: Leitor, sessao: SessaoBanco
) -> FileResponse:
    """Foto de uma montagem entregue, para escolher e mostrar nos projetos."""
    with _erros(sessao):
        try:
            montagem = montagem_service.obter(sessao, None, montagem_id)
            if montagem.etapa < ENTREGUE:
                raise servico.ProjetoNaoEncontrado
            item = montagem_service.foto_da(montagem, foto_id)
        except montagem_service.MontagemNaoEncontrada:
            raise servico.ProjetoNaoEncontrado from None
    return arquivos.resposta_imagem(montagem_service.caminho(item))


def _saida(projeto: ProjetoPortfolio) -> ProjetoSaida:
    """Projeto com a montagem de origem e as fotos que continuam ativas."""
    return ProjetoSaida(
        id=projeto.id,
        montagem_id=projeto.montagem_id,
        montagem=projeto.montagem.codigo,
        cliente=projeto.montagem.venda.cliente.nome,
        titulo=projeto.titulo,
        ambiente=projeto.ambiente,
        estilo=projeto.estilo,
        descricao=projeto.descricao,
        fotos=servico.fotos(projeto),
        fotos_da_montagem=[f.id for f in montagem_service.fotos(projeto.montagem)],
        publicado=projeto.publicado_em is not None,
        publicado_em=projeto.publicado_em,
    )


@contextmanager
def _erros(sessao: Session) -> Iterator[None]:
    """Desfaz a transação e traduz erros do portfólio em respostas HTTP."""
    try:
        yield
    except servico.ProjetoNaoEncontrado:
        sessao.rollback()
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Não encontrado.") from None
    except servico.OperacaoInvalida as erro:
        sessao.rollback()
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, erro.mensagem) from None
