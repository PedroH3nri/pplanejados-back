import uuid
from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, Index, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.banco import Base
from app.shared.entidade import agora_utc


class RegistroAuditoria(Base):
    """Registro imutável de uma ação relevante: quem fez, o quê, quando e de onde."""

    __tablename__ = "auditoria"
    __table_args__ = (
        Index("ix_auditoria_recente", "criado_em"),
        Index("ix_auditoria_entidade_recente", "entidade_id", "criado_em"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora_utc)
    usuario_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("usuario.id"))
    entidade: Mapped[str] = mapped_column(String(40))
    entidade_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    acao: Mapped[str] = mapped_column(String(60))
    antes: Mapped[dict | None] = mapped_column(JSON)
    depois: Mapped[dict | None] = mapped_column(JSON)
    ip: Mapped[str | None] = mapped_column(String(45))
