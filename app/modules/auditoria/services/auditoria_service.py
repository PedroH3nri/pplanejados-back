import enum
import uuid
from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.auditoria.models import RegistroAuditoria
from app.modules.usuarios.models import Usuario


def registrar(
    sessao: Session,
    autor: Any,
    entidade: str,
    entidade_id: uuid.UUID | None,
    acao: str,
    antes: dict | None,
    depois: dict | None,
    ip: str | None,
) -> None:
    """Grava uma ação na auditoria (o commit fica com quem chamou)."""
    sessao.add(
        RegistroAuditoria(
            usuario_id=getattr(autor, "id", None),
            entidade=entidade,
            entidade_id=entidade_id,
            acao=acao,
            antes=_serializavel(antes),
            depois=_serializavel(depois),
            ip=ip,
        )
    )


def listar(
    sessao: Session, entidade: str | None, limite: int, deslocamento: int
) -> tuple[list[RegistroAuditoria], int]:
    """Lista registros do mais novo para o mais antigo, com filtro opcional por entidade."""
    consulta = select(RegistroAuditoria)
    if entidade:
        consulta = consulta.where(RegistroAuditoria.entidade == entidade)
    total = sessao.scalar(select(func.count()).select_from(consulta.subquery())) or 0
    itens = sessao.scalars(
        consulta.order_by(RegistroAuditoria.criado_em.desc()).limit(limite).offset(deslocamento)
    )
    return list(itens), total


def historico(
    sessao: Session, entidade_ids: list[uuid.UUID], limite: int = 100
) -> list[RegistroAuditoria]:
    """Registros ligados a um conjunto de entidades, do mais novo para o mais antigo."""
    if not entidade_ids:
        return []
    consulta = (
        select(RegistroAuditoria)
        .where(RegistroAuditoria.entidade_id.in_(entidade_ids))
        .order_by(RegistroAuditoria.criado_em.desc())
        .limit(limite)
    )
    return list(sessao.scalars(consulta))


def nomes_dos_autores(sessao: Session, registros: list[RegistroAuditoria]) -> dict:
    """Nome de cada autor dos registros, buscados numa consulta só."""
    ids = {r.usuario_id for r in registros if r.usuario_id}
    if not ids:
        return {}
    return dict(sessao.execute(select(Usuario.id, Usuario.nome).where(Usuario.id.in_(ids))).all())


def _serializavel(dados: dict | None) -> dict | None:
    """Converte enums, decimais, datas e UUIDs para tipos aceitos em JSON."""
    if dados is None:
        return None
    return {chave: _valor_json(valor) for chave, valor in dados.items()}


def _valor_json(valor: Any) -> Any:
    """Converte um valor isolado para JSON."""
    if isinstance(valor, enum.Enum):
        return valor.value
    if isinstance(valor, Decimal):
        return str(valor)
    if isinstance(valor, uuid.UUID):
        return str(valor)
    if isinstance(valor, date):
        return valor.isoformat()
    return valor
