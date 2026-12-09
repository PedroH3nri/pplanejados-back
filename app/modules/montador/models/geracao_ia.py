"""Registro das gerações com IA: limite diário por pedido, tentativas e custo em tokens."""

import uuid
from datetime import date, datetime

from sqlalchemy import JSON, Date, DateTime, Integer, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.banco import Base


class MontadorGeracaoIa(Base):
    """Um pedido à IA: quem, quando, tipo, tokens, resultado, o arranjo e as chamadas feitas."""

    __tablename__ = "montador_geracao_ia"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    usuario_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    dia: Mapped[date] = mapped_column(Date, index=True)
    tipo: Mapped[str] = mapped_column(String(20))
    modelo: Mapped[str] = mapped_column(String(60))
    tokens_entrada: Mapped[int] = mapped_column(Integer, default=0)
    tokens_saida: Mapped[int] = mapped_column(Integer, default=0)
    resultado: Mapped[str] = mapped_column(String(20))
    plano: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    tentativas: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    composicoes: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
