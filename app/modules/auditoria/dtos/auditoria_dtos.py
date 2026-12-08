import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ItemHistorico(BaseModel):
    """Evento do histórico de um registro (sem IP)."""

    model_config = ConfigDict(from_attributes=True)

    criado_em: datetime
    usuario_nome: str | None = None
    entidade: str
    acao: str
    antes: dict | None
    depois: dict | None


class RegistroAuditoriaSaida(BaseModel):
    """Linha do log de auditoria."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    criado_em: datetime
    usuario_id: uuid.UUID | None
    usuario_nome: str | None = None
    entidade: str
    entidade_id: uuid.UUID | None
    acao: str
    antes: dict | None
    depois: dict | None
    ip: str | None
