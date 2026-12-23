"""Configuração da IA (linha única): chave cifrada, modelo e limite que o gerente escolhe."""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.banco import Base
from app.shared.entidade import Entidade


class ConfiguracaoIa(Entidade, Base):
    """Chave da API cifrada (só o final às claras), modelo e limite; vazio = padrão do servidor."""

    __tablename__ = "configuracao_ia"

    chave_cifrada: Mapped[str | None] = mapped_column(Text)
    chave_final: Mapped[str | None] = mapped_column(String(4))
    chave_por: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    chave_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    modelo: Mapped[str | None] = mapped_column(String(60))
    limite_dia: Mapped[int | None] = mapped_column(Integer)
