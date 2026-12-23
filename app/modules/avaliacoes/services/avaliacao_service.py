"""Avaliações: link privado pelo WhatsApp, resposta do cliente, aprovação e o que vai ao site."""

import hashlib
import secrets
import uuid
from datetime import timedelta
from urllib.parse import quote

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.modules.auditoria.services.auditoria_service import registrar
from app.modules.avaliacoes.dtos.avaliacao_dtos import RespostaAvaliacao
from app.modules.avaliacoes.models import Avaliacao, SituacaoAvaliacao
from app.modules.clientes.models import TipoPessoa
from app.modules.montagens.models import ENTREGUE, FotoMontagem, Montagem
from app.modules.montagens.services import montagem_service
from app.modules.usuarios.models import Usuario
from app.shared.entidade import agora_utc

VALIDADE = timedelta(days=30)
S = SituacaoAvaliacao


class AvaliacaoNaoEncontrada(LookupError):
    """Avaliação inexistente."""


class LinkInvalido(LookupError):
    """Link de avaliação inexistente, já respondido ou vencido."""


class OperacaoInvalida(ValueError):
    """Pedido fora da regra das avaliações, com a mensagem para a tela."""

    def __init__(self, mensagem: str) -> None:
        """Guarda a mensagem mostrada ao usuário."""
        super().__init__(mensagem)
        self.mensagem = mensagem


def pedir(
    sessao: Session, usuario: Usuario, montagem_id: uuid.UUID, ip: str | None
) -> tuple[Avaliacao, str]:
    """Gera (ou renova) o link de avaliação da montagem entregue e devolve o token em claro."""
    montagem = montagem_service.obter(sessao, usuario, montagem_id, travar=True)
    if montagem.etapa < ENTREGUE:
        raise OperacaoInvalida("O link de avaliação só vai para montagem entregue.")
    token = secrets.token_urlsafe(32)
    agora = agora_utc()
    avaliacao = sessao.scalar(select(Avaliacao).where(Avaliacao.montagem_id == montagem.id))
    if avaliacao and avaliacao.situacao != S.AGUARDANDO:
        raise OperacaoInvalida("O cliente já respondeu esta avaliação.")
    if avaliacao is None:
        avaliacao = Avaliacao(montagem_id=montagem.id, envios=0, criado_por=usuario.id)
        sessao.add(avaliacao)
    avaliacao.token_hash = _hash(token)
    avaliacao.enviado_em = agora
    avaliacao.expira_em = agora + VALIDADE
    avaliacao.envios += 1
    sessao.flush()
    depois = {"montagem": montagem.codigo, "envios": avaliacao.envios}
    registrar(sessao, usuario, "avaliacao", avaliacao.id, "enviar_link", None, depois, ip)
    sessao.commit()
    return avaliacao, token


def link(token: str) -> str:
    """Endereço da página de avaliação no app."""
    return f"{settings.app_url.rstrip('/')}/avaliar/{token}"


def whatsapp(montagem: Montagem, token: str) -> str:
    """Conversa do WhatsApp com o cliente, já com a mensagem e o link."""
    cliente = montagem.venda.cliente
    mensagem = (
        f"Olá, {primeiro_nome(cliente.nome)}! Seus móveis estão montados. "
        f"Conta pra gente como foi? Leva 1 minuto: {link(token)}"
    )
    return f"https://wa.me/55{cliente.telefone}?text={quote(mensagem)}"


def convite(sessao: Session, token: str) -> Avaliacao:
    """Avaliação do link, se ainda espera resposta e não venceu."""
    avaliacao = sessao.scalar(
        select(Avaliacao).where(
            Avaliacao.token_hash == _hash(token),
            Avaliacao.situacao == S.AGUARDANDO,
            Avaliacao.expira_em > agora_utc(),
            Avaliacao.ativo,
        )
    )
    if avaliacao is None:
        raise LinkInvalido
    return avaliacao


def responder(sessao: Session, token: str, dados: RespostaAvaliacao, ip: str | None) -> None:
    """Grava a resposta do cliente; o link deixa de valer e a avaliação vai para aprovação."""
    avaliacao = convite(sessao, token)
    montagem = avaliacao.montagem
    avaliacao.nota = dados.nota
    avaliacao.texto = dados.texto
    avaliacao.autoriza_publicar = dados.autoriza_publicar
    avaliacao.nome_publico = nome_publico(montagem.venda.cliente)
    avaliacao.bairro = montagem_service.bairro(sessao, montagem)[:100] or None
    avaliacao.token_hash = None
    avaliacao.respondida_em = agora_utc()
    avaliacao.situacao = S.APROVAR
    depois = {"nota": dados.nota, "autoriza_publicar": dados.autoriza_publicar}
    registrar(sessao, None, "avaliacao", avaliacao.id, "responder", None, depois, ip)
    sessao.commit()


def listar(
    sessao: Session, situacao: SituacaoAvaliacao, limite: int, deslocamento: int
) -> tuple[list[Avaliacao], int]:
    """Avaliações de uma aba, das mais recentes para as mais antigas."""
    filtro = (Avaliacao.situacao == situacao) & Avaliacao.ativo
    ordem = Avaliacao.enviado_em if situacao == S.AGUARDANDO else Avaliacao.respondida_em
    total = sessao.scalar(select(func.count()).select_from(Avaliacao).where(filtro))
    itens = sessao.scalars(
        select(Avaliacao).where(filtro).order_by(ordem.desc()).limit(limite).offset(deslocamento)
    ).unique()
    return list(itens), total or 0


def resumo(sessao: Session) -> dict:
    """Quantas avaliações em cada aba e a nota média das respondidas."""
    contagem = dict(
        sessao.execute(
            select(Avaliacao.situacao, func.count())
            .where(Avaliacao.ativo)
            .group_by(Avaliacao.situacao)
        ).all()
    )
    media = sessao.scalar(
        select(func.avg(Avaliacao.nota)).where(Avaliacao.nota.is_not(None), Avaliacao.ativo)
    )
    return {
        "aprovar": contagem.get(S.APROVAR, 0),
        "aguardando": contagem.get(S.AGUARDANDO, 0),
        "publicada": contagem.get(S.PUBLICADA, 0),
        "nota_media": round(float(media), 1) if media is not None else None,
    }


def aprovar(
    sessao: Session, usuario: Usuario, avaliacao_id: uuid.UUID, ip: str | None
) -> Avaliacao:
    """Publica no site a avaliação respondida, só se o cliente autorizou."""
    avaliacao = _obter(sessao, avaliacao_id)
    if avaliacao.situacao != S.APROVAR:
        raise OperacaoInvalida("Só avaliação respondida e ainda não aprovada pode ser publicada.")
    if not avaliacao.autoriza_publicar:
        raise OperacaoInvalida("O cliente não autorizou publicar esta avaliação.")
    return _moderar(sessao, usuario, avaliacao, S.PUBLICADA, ip)


def arquivar(
    sessao: Session, usuario: Usuario, avaliacao_id: uuid.UUID, ip: str | None
) -> Avaliacao:
    """Arquiva a avaliação respondida ou tira do site a publicada."""
    avaliacao = _obter(sessao, avaliacao_id)
    if avaliacao.situacao not in (S.APROVAR, S.PUBLICADA):
        raise OperacaoInvalida("Só avaliação respondida pode ser arquivada.")
    return _moderar(sessao, usuario, avaliacao, S.ARQUIVADA, ip)


def _moderar(
    sessao: Session, usuario: Usuario, avaliacao: Avaliacao, nova: SituacaoAvaliacao, ip: str | None
) -> Avaliacao:
    """Troca a situação, guarda quem decidiu e registra na auditoria."""
    antes = {"situacao": avaliacao.situacao.value}
    avaliacao.situacao = nova
    avaliacao.moderada_em = agora_utc()
    avaliacao.moderada_por = usuario.id
    registrar(
        sessao, usuario, "avaliacao", avaliacao.id, nova.value, antes, {"situacao": nova.value}, ip
    )
    sessao.commit()
    return avaliacao


def publicadas(sessao: Session, limite: int, deslocamento: int) -> tuple[list[Avaliacao], int]:
    """Avaliações aprovadas e autorizadas, das mais novas para as mais antigas."""
    filtro = (Avaliacao.situacao == S.PUBLICADA) & Avaliacao.autoriza_publicar & Avaliacao.ativo
    total = sessao.scalar(select(func.count()).select_from(Avaliacao).where(filtro))
    itens = sessao.scalars(
        select(Avaliacao)
        .where(filtro)
        .order_by(Avaliacao.moderada_em.desc())
        .limit(limite)
        .offset(deslocamento)
    ).unique()
    return list(itens), total or 0


def publicada(sessao: Session, avaliacao_id: uuid.UUID) -> Avaliacao:
    """Avaliação publicada pelo id; erro se não existe ou não está no site."""
    avaliacao = sessao.get(Avaliacao, avaliacao_id)
    if (
        avaliacao is None
        or not avaliacao.ativo
        or avaliacao.situacao != S.PUBLICADA
        or not avaliacao.autoriza_publicar
    ):
        raise AvaliacaoNaoEncontrada
    return avaliacao


def capa(avaliacao: Avaliacao) -> FotoMontagem | None:
    """Primeira foto da montagem avaliada, se houver."""
    fotos = montagem_service.fotos(avaliacao.montagem)
    return fotos[0] if fotos else None


def situacoes_das_montagens(sessao: Session, ids: list[uuid.UUID]) -> dict[uuid.UUID, str]:
    """Situação da avaliação de cada montagem (as que ainda não pediram ficam de fora)."""
    if not ids:
        return {}
    linhas = sessao.execute(
        select(Avaliacao.montagem_id, Avaliacao.situacao).where(Avaliacao.montagem_id.in_(ids))
    ).all()
    return {montagem_id: situacao.value for montagem_id, situacao in linhas}


def primeiro_nome(nome: str) -> str:
    """Primeiro nome, para a mensagem e a página do link."""
    return nome.split()[0] if nome.strip() else ""


def nome_publico(cliente) -> str:
    """Nome que o site mostra: primeiro nome e inicial do sobrenome, ou o nome da empresa."""
    if cliente.tipo == TipoPessoa.PJ:
        return cliente.nome[:60]
    partes = cliente.nome.split()
    if len(partes) < 2:
        return partes[0][:60] if partes else ""
    return f"{partes[0]} {partes[-1][0]}."[:60]


def _obter(sessao: Session, avaliacao_id: uuid.UUID) -> Avaliacao:
    """Avaliação pelo id, travada para a mudança; erro se não existe."""
    avaliacao = sessao.scalar(
        select(Avaliacao)
        .where(Avaliacao.id == avaliacao_id, Avaliacao.ativo)
        .with_for_update(of=Avaliacao)
    )
    if avaliacao is None:
        raise AvaliacaoNaoEncontrada
    return avaliacao


def _hash(token: str) -> str:
    """Hash SHA-256 do token: o banco nunca guarda o link em claro."""
    return hashlib.sha256(token.encode()).hexdigest()
