"""Portfólio do site: projetos feitos das fotos de montagens entregues, publicar e tirar."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.auditoria.services.auditoria_service import registrar
from app.modules.montagens.models import ENTREGUE, FotoMontagem
from app.modules.montagens.services import montagem_service
from app.modules.portfolio.dtos.portfolio_dtos import DadosProjeto, NovoProjeto
from app.modules.portfolio.models import ProjetoPortfolio
from app.modules.usuarios.models import Usuario
from app.shared.entidade import agora_utc


class ProjetoNaoEncontrado(LookupError):
    """Projeto, montagem ou foto inexistente ou fora do site."""


class OperacaoInvalida(ValueError):
    """Pedido fora da regra do portfólio, com a mensagem para a tela."""

    def __init__(self, mensagem: str) -> None:
        """Guarda a mensagem mostrada ao usuário."""
        super().__init__(mensagem)
        self.mensagem = mensagem


def listar(sessao: Session, limite: int, deslocamento: int) -> tuple[list[ProjetoPortfolio], int]:
    """Projetos do portfólio, dos mais novos para os mais antigos."""
    filtro = ProjetoPortfolio.ativo
    total = sessao.scalar(select(func.count()).select_from(ProjetoPortfolio).where(filtro))
    itens = sessao.scalars(
        select(ProjetoPortfolio)
        .where(filtro)
        .order_by(ProjetoPortfolio.criado_em.desc())
        .limit(limite)
        .offset(deslocamento)
    ).unique()
    return list(itens), total or 0


def criar(
    sessao: Session, usuario: Usuario, dados: NovoProjeto, ip: str | None
) -> ProjetoPortfolio:
    """Cria o projeto (rascunho) de uma montagem entregue com as fotos escolhidas."""
    try:
        montagem = montagem_service.obter(sessao, None, dados.montagem_id)
    except montagem_service.MontagemNaoEncontrada:
        raise ProjetoNaoEncontrado from None
    if montagem.etapa < ENTREGUE:
        raise OperacaoInvalida("O projeto nasce de uma montagem já entregue.")
    projeto = ProjetoPortfolio(montagem_id=montagem.id, criado_por=usuario.id, fotos=[])
    projeto.montagem = montagem
    _aplicar(projeto, dados)
    sessao.add(projeto)
    sessao.flush()
    registrar(
        sessao, usuario, "projeto_portfolio", projeto.id, "criar", None, _retrato(projeto), ip
    )
    sessao.commit()
    return projeto


def atualizar(
    sessao: Session, usuario: Usuario, projeto_id: uuid.UUID, dados: DadosProjeto, ip: str | None
) -> ProjetoPortfolio:
    """Troca título, ambiente, estilo, descrição e fotos do projeto."""
    projeto = obter(sessao, projeto_id)
    antes = _retrato(projeto)
    _aplicar(projeto, dados)
    if projeto.publicado_em and not projeto.fotos:
        raise OperacaoInvalida("Projeto publicado precisa de pelo menos uma foto.")
    registrar(
        sessao, usuario, "projeto_portfolio", projeto.id, "editar", antes, _retrato(projeto), ip
    )
    sessao.commit()
    return projeto


def publicar(
    sessao: Session, usuario: Usuario, projeto_id: uuid.UUID, no_site: bool, ip: str | None
) -> ProjetoPortfolio:
    """Coloca o projeto na galeria do site ou tira dela."""
    projeto = obter(sessao, projeto_id)
    if no_site and not fotos(projeto):
        raise OperacaoInvalida("Escolha pelo menos uma foto antes de publicar.")
    antes = {"publicado": projeto.publicado_em is not None}
    projeto.publicado_em = (projeto.publicado_em or agora_utc()) if no_site else None
    acao = "publicar" if no_site else "tirar_do_site"
    registrar(
        sessao, usuario, "projeto_portfolio", projeto.id, acao, antes, {"publicado": no_site}, ip
    )
    sessao.commit()
    return projeto


def obter(sessao: Session, projeto_id: uuid.UUID) -> ProjetoPortfolio:
    """Projeto pelo id; erro se não existe."""
    projeto = sessao.get(ProjetoPortfolio, projeto_id)
    if projeto is None or not projeto.ativo:
        raise ProjetoNaoEncontrado
    return projeto


def fotos(projeto: ProjetoPortfolio) -> list[uuid.UUID]:
    """Fotos escolhidas que continuam ativas na montagem, na ordem do projeto."""
    ativas = {f.id for f in montagem_service.fotos(projeto.montagem)}
    return [uuid.UUID(str(i)) for i in projeto.fotos if uuid.UUID(str(i)) in ativas]


def publicados(
    sessao: Session, ambiente: str | None, limite: int, deslocamento: int
) -> tuple[list[ProjetoPortfolio], int]:
    """Projetos no site (com ao menos uma foto), dos publicados mais recentes primeiro."""
    filtro = ProjetoPortfolio.publicado_em.is_not(None) & ProjetoPortfolio.ativo
    if ambiente:
        filtro &= ProjetoPortfolio.ambiente == ambiente
    total = sessao.scalar(select(func.count()).select_from(ProjetoPortfolio).where(filtro))
    itens = sessao.scalars(
        select(ProjetoPortfolio)
        .where(filtro)
        .order_by(ProjetoPortfolio.publicado_em.desc())
        .limit(limite)
        .offset(deslocamento)
    ).unique()
    return list(itens), total or 0


def publicado(sessao: Session, projeto_id: uuid.UUID) -> ProjetoPortfolio:
    """Projeto que está no site; erro se não existe ou é rascunho."""
    projeto = obter(sessao, projeto_id)
    if projeto.publicado_em is None:
        raise ProjetoNaoEncontrado
    return projeto


def foto(projeto: ProjetoPortfolio, foto_id: uuid.UUID) -> FotoMontagem:
    """Foto ativa escolhida no projeto; erro se não for dele."""
    if foto_id not in fotos(projeto):
        raise ProjetoNaoEncontrado
    try:
        return montagem_service.foto_da(projeto.montagem, foto_id)
    except montagem_service.MontagemNaoEncontrada:
        raise ProjetoNaoEncontrado from None


def _aplicar(projeto: ProjetoPortfolio, dados: DadosProjeto) -> None:
    """Copia os campos e confere que cada foto é da montagem do projeto."""
    ativas = {f.id for f in montagem_service.fotos(projeto.montagem)}
    if any(f not in ativas for f in dados.fotos):
        raise OperacaoInvalida("Escolha só fotos desta montagem.")
    projeto.titulo = dados.titulo
    projeto.ambiente = dados.ambiente
    projeto.estilo = dados.estilo
    projeto.descricao = dados.descricao or None
    projeto.fotos = [str(f) for f in dados.fotos]


def _retrato(projeto: ProjetoPortfolio) -> dict:
    """Campos do projeto para a auditoria."""
    return {
        "titulo": projeto.titulo,
        "ambiente": projeto.ambiente,
        "estilo": projeto.estilo,
        "fotos": len(projeto.fotos),
    }
