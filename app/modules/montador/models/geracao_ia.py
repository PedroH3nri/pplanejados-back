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


class MontadorLicaoEstilo(Base):
    """Lição do caderno do marceneiro de um estilo: candidata até repetir ou ser aprovada."""

    __tablename__ = "montador_licao_estilo"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    estilo_id: Mapped[str] = mapped_column(String(60), index=True)
    texto: Mapped[str] = mapped_column(String(600))
    estado: Mapped[str] = mapped_column(String(12), default="candidata")
    vezes: Mapped[int] = mapped_column(Integer, default=1)
    geracoes: Mapped[list] = mapped_column(JSON, default=list)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    mudou_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
