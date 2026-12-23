import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.banco import Base
from app.shared.entidade import agora_utc


class SessaoUsuario(Base):
    """Aparelho em que a conta está aberta: nasce no login e morre no logout ou ao ser tirado."""

    __tablename__ = "sessao_usuario"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    usuario_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("usuario.id"), index=True)
    aparelho: Mapped[str] = mapped_column(String(60))
    criada_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora_utc)
    usada_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora_utc)
    encerrada_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
