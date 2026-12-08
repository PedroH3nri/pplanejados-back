import uuid
from datetime import UTC, datetime

from sqlalchemy import DateTime, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column


def agora_utc() -> datetime:
    """Devolve o instante atual em UTC."""
    return datetime.now(UTC)


class Entidade:
    """Campos comuns: id UUID, datas de criação e alteração, autor e exclusão lógica."""

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=agora_utc, server_default=func.now()
    )
    atualizado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=agora_utc, onupdate=agora_utc, server_default=func.now()
    )
    criado_por: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    ativo: Mapped[bool] = mapped_column(default=True, server_default="true")
