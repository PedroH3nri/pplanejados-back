import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.auditoria.services.auditoria_service import registrar
from app.modules.equipe.dtos.equipe_dtos import EquipeEntrada
from app.modules.equipe.models import Equipe, Funcionario
from app.modules.usuarios.models import Usuario


class EquipeNaoEncontrada(Exception):
    """Equipe que não existe."""


class NomeDeEquipeEmUso(Exception):
    """Já existe equipe com este nome."""


class MembrosInvalidos(Exception):
    """Pessoa inativa, que não trabalha em obra, ou líder fora da equipe."""


def listar(sessao: Session) -> list[Equipe]:
    """Equipes ativas em ordem alfabética."""
    consulta = select(Equipe).where(Equipe.ativo.is_(True)).order_by(Equipe.nome)
    return list(sessao.scalars(consulta).unique())


def obter(sessao: Session, equipe_id: uuid.UUID) -> Equipe:
    """Busca uma equipe pelo id."""
    equipe = sessao.get(Equipe, equipe_id)
    if equipe is None or not equipe.ativo:
        raise EquipeNaoEncontrada
    return equipe


def salvar(
    sessao: Session,
    equipe_id: uuid.UUID | None,
    dados: EquipeEntrada,
    autor: Usuario,
    ip: str | None,
) -> Equipe:
    """Cria ou altera a equipe; quem entra sai da equipe em que estava."""
    equipe = obter(sessao, equipe_id) if equipe_id else Equipe(criado_por=autor.id)
    _conferir_nome(sessao, dados.nome, equipe.id)
    pessoas = _pessoas(sessao, dados.membros)
    if dados.lider_id is not None and dados.lider_id not in {p.id for p in pessoas}:
        raise MembrosInvalidos("O líder precisa ser uma das pessoas da equipe.")
    antes = _resumo(equipe) if equipe_id else None
    equipe.nome = dados.nome
    if equipe_id is None:
        sessao.add(equipe)
        sessao.flush()
    for pessoa in list(equipe.membros):
        if pessoa not in pessoas:
            pessoa.equipe = None
    for pessoa in pessoas:
        anterior = pessoa.equipe
        if anterior is not None and anterior is not equipe and anterior.lider_id == pessoa.id:
            anterior.lider = None
        pessoa.equipe = equipe
    equipe.lider = next((p for p in pessoas if p.id == dados.lider_id), None)
    sessao.flush()
    sessao.refresh(equipe, ["membros"])
    acao = "alterar" if equipe_id else "criar"
    registrar(sessao, autor, "equipe", equipe.id, acao, antes, _resumo(equipe), ip)
    sessao.commit()
    return equipe


def _conferir_nome(sessao: Session, nome: str, equipe_id: uuid.UUID | None) -> None:
    """O nome da equipe não repete, sem diferenciar maiúsculas."""
    consulta = select(Equipe.id).where(func.lower(Equipe.nome) == nome.lower())
    if equipe_id is not None:
        consulta = consulta.where(Equipe.id != equipe_id)
    if sessao.scalar(consulta) is not None:
        raise NomeDeEquipeEmUso


def _pessoas(sessao: Session, ids: list[uuid.UUID]) -> list[Funcionario]:
    """Funcionários ativos que trabalham nas obras, sem repetir."""
    unicos = list(dict.fromkeys(ids))
    pessoas = list(sessao.scalars(select(Funcionario).where(Funcionario.id.in_(unicos))).unique())
    if len(pessoas) != len(unicos) or any(not p.ativo or not p.de_montagem for p in pessoas):
        raise MembrosInvalidos("Só entram pessoas ativas que trabalham nas obras.")
    return pessoas


def _resumo(equipe: Equipe) -> dict:
    """O que a auditoria guarda da equipe."""
    return {
        "nome": equipe.nome,
        "membros": sorted(p.nome_atual for p in equipe.membros),
        "lider": equipe.lider.nome_atual if equipe.lider else None,
    }
