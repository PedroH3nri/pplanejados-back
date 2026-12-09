"""Rotas das montagens: cartões, passos, agenda da equipe, fotos e pedido de avaliação."""

import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.modules.avaliacoes.services import avaliacao_service
from app.modules.montagens.dtos.montagem_dtos import (
    AgendaMontagem,
    FotoMontagemSaida,
    MontagemSaida,
    PedidoAvaliacao,
    PendenciaMontagem,
)
from app.modules.montagens.models import ENTREGUE, PASSOS_MONTAGEM, Montagem
from app.modules.montagens.services import montagem_service as servico
from app.modules.producao.models import ETAPAS_MARMORARIA
from app.modules.usuarios.models import Usuario
from app.shared import arquivos
from app.shared.arquivos import TAMANHO_MAXIMO, ImagemInvalida
from app.shared.autenticacao import SessaoBanco, exigir, ip_cliente
from app.shared.paginacao import Pagina
from app.shared.permissoes import Acao

router = APIRouter(prefix="/montagens", tags=["montagens"])
Leitor = Annotated[Usuario, Depends(exigir(Acao.VER_MONTAGENS))]
Equipe = Annotated[Usuario, Depends(exigir(Acao.EDITAR_MONTAGENS))]
Pedinte = Annotated[Usuario, Depends(exigir(Acao.PEDIR_AVALIACAO))]
Limite = Annotated[int, Query(ge=1, le=100)]
Deslocamento = Annotated[int, Query(ge=0)]


@router.get("")
def listar(
    usuario: Leitor,
    sessao: SessaoBanco,
    entregues: bool = False,
    limite: Limite = 10,
    deslocamento: Deslocamento = 0,
) -> Pagina[MontagemSaida]:
    """Montagens em andamento (próximo compromisso primeiro) ou já entregues."""
    itens, total = servico.listar(sessao, usuario, entregues, limite, deslocamento)
    return Pagina(itens=saidas(sessao, itens), total=total)


@router.get("/{montagem_id}")
def obter(montagem_id: uuid.UUID, usuario: Leitor, sessao: SessaoBanco) -> MontagemSaida:
    """Uma montagem."""
    with _erros(sessao):
        return saidas(sessao, [servico.obter(sessao, usuario, montagem_id)])[0]


@router.post("/{montagem_id}/avancar")
def avancar(
    montagem_id: uuid.UUID, usuario: Equipe, sessao: SessaoBanco, request: Request
) -> MontagemSaida:
    """Conclui o passo atual: entrega, montagem, ajustes ou vistoria."""
    with _erros(sessao):
        montagem = servico.avancar(sessao, usuario, montagem_id, ip_cliente(request))
    return saidas(sessao, [montagem])[0]


@router.put("/{montagem_id}/agenda")
def agendar(
    montagem_id: uuid.UUID,
    dados: AgendaMontagem,
    usuario: Equipe,
    sessao: SessaoBanco,
    request: Request,
) -> MontagemSaida:
    """Define a equipe e o próximo compromisso."""
    with _erros(sessao):
        montagem = servico.agendar(sessao, usuario, montagem_id, dados, ip_cliente(request))
    return saidas(sessao, [montagem])[0]


@router.post("/{montagem_id}/fotos", status_code=status.HTTP_201_CREATED)
async def adicionar_foto(
    montagem_id: uuid.UUID, foto: UploadFile, usuario: Equipe, sessao: SessaoBanco, request: Request
) -> FotoMontagemSaida:
    """Envia uma foto da montagem (JPEG, PNG ou WebP até 5 MB)."""
    conteudo = await foto.read(TAMANHO_MAXIMO + 1)
    with _erros(sessao):
        item = servico.adicionar_foto(sessao, usuario, montagem_id, conteudo, ip_cliente(request))
    return FotoMontagemSaida.model_validate(item)


@router.get("/{montagem_id}/fotos/{foto_id}")
def baixar_foto(
    montagem_id: uuid.UUID, foto_id: uuid.UUID, usuario: Leitor, sessao: SessaoBanco
) -> FileResponse:
    """Arquivo da foto (só para quem vê a montagem)."""
    with _erros(sessao):
        foto = servico.foto_da(servico.obter(sessao, usuario, montagem_id), foto_id)
    return arquivos.resposta_imagem(servico.caminho(foto))


@router.delete("/{montagem_id}/fotos/{foto_id}", status_code=status.HTTP_204_NO_CONTENT)
def remover_foto(
    montagem_id: uuid.UUID,
    foto_id: uuid.UUID,
    usuario: Equipe,
    sessao: SessaoBanco,
    request: Request,
) -> None:
    """Tira a foto da montagem (e dos projetos do portfólio)."""
    with _erros(sessao):
        servico.remover_foto(sessao, usuario, montagem_id, foto_id, ip_cliente(request))


@router.post("/{montagem_id}/avaliacao")
def pedir_avaliacao(
    montagem_id: uuid.UUID, usuario: Pedinte, sessao: SessaoBanco, request: Request
) -> PedidoAvaliacao:
    """Gera o link de avaliação (vale 30 dias) e a conversa do WhatsApp com a mensagem."""
    with _erros(sessao):
        avaliacao, token = avaliacao_service.pedir(
            sessao, usuario, montagem_id, ip_cliente(request)
        )
    return PedidoAvaliacao(
        link=avaliacao_service.link(token),
        whatsapp=avaliacao_service.whatsapp(avaliacao.montagem, token),
        expira_em=avaliacao.expira_em,
    )


def saidas(sessao: Session, montagens: list[Montagem]) -> list[MontagemSaida]:
    """Cartões das montagens com a situação da avaliação de cada uma."""
    avaliacoes = avaliacao_service.situacoes_das_montagens(sessao, [m.id for m in montagens])
    return [_saida(sessao, m, avaliacoes.get(m.id)) for m in montagens]


def _saida(sessao: Session, montagem: Montagem, avaliacao: str | None) -> MontagemSaida:
    """Cartão de uma montagem."""
    entregue = montagem.etapa >= ENTREGUE
    equipe = montagem.equipe
    pendencias = [
        PendenciaMontagem(codigo=p.codigo, titulo=p.titulo, etapa_nome=ETAPAS_MARMORARIA[p.etapa])
        for p in montagem.ordem.marmoraria
        if p.etapa < len(ETAPAS_MARMORARIA) - 1
    ]
    return MontagemSaida(
        id=montagem.id,
        codigo=montagem.codigo,
        venda=montagem.venda.codigo,
        ordem_id=montagem.ordem_id,
        ordem=montagem.ordem.codigo,
        cliente=montagem.venda.cliente.nome,
        ambientes=servico.ambientes(montagem),
        bairro=servico.bairro(sessao, montagem),
        moveis=[m.get("nome") or "Móvel" for m in montagem.ordem.moveis],
        etapa=montagem.etapa,
        etapa_nome=PASSOS_MONTAGEM[montagem.etapa],
        proximo_passo=None if entregue else PASSOS_MONTAGEM[montagem.etapa],
        equipe_id=montagem.equipe_id,
        equipe=" e ".join(p.nome.split()[0] for p in equipe.membros) if equipe else None,
        proximo_em=montagem.proximo_em,
        proximo_nota=montagem.proximo_nota,
        atrasada=servico.atrasada(montagem),
        pendencias=pendencias,
        fotos=[FotoMontagemSaida.model_validate(f) for f in servico.fotos(montagem)],
        passos=montagem.passos,
        concluida_em=montagem.concluida_em,
        avaliacao=avaliacao,
    )


@contextmanager
def _erros(sessao: Session) -> Iterator[None]:
    """Desfaz a transação e traduz erros da montagem em respostas HTTP."""
    try:
        yield
    except (servico.MontagemNaoEncontrada, avaliacao_service.AvaliacaoNaoEncontrada):
        sessao.rollback()
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Não encontrado.") from None
    except ImagemInvalida:
        sessao.rollback()
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Envie uma foto JPEG, PNG ou WebP de até 5 MB."
        ) from None
    except (servico.OperacaoInvalida, avaliacao_service.OperacaoInvalida) as erro:
        sessao.rollback()
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, erro.mensagem) from None
