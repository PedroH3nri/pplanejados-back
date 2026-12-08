"""Cadastros do montador no banco: texturas e modelos de puxador."""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Numeric, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.banco import Base


class MontadorTextura(Base):
    """Textura disponível no montador (chapa, revestimento, miolo ou pintura do metalon)."""

    __tablename__ = "montador_textura"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    nome: Mapped[str] = mapped_column(String(80))
    grupo: Mapped[str] = mapped_column(String(40))
    tipo: Mapped[str] = mapped_column(String(20))
    base: Mapped[str] = mapped_column(String(7))
    veio: Mapped[str] = mapped_column(String(7), default="")
    metal: Mapped[bool] = mapped_column(Boolean, default=False)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)
    atualizado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class MontadorModeloPuxador(Base):
    """Modelo de puxador do catálogo; o 3D, a usinagem e o preço saem destas medidas."""

    __tablename__ = "montador_modelo_puxador"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    nome: Mapped[str] = mapped_column(String(80))
    forma: Mapped[str] = mapped_column(String(20))
    contorno: Mapped[str] = mapped_column(String(20), default="retangulo")
    comprimento: Mapped[float] = mapped_column(Numeric(8, 2), default=120)
    altura: Mapped[float] = mapped_column(Numeric(8, 2), default=12)
    projecao: Mapped[float] = mapped_column(Numeric(8, 2), default=30)
    entre_furos: Mapped[float] = mapped_column(Numeric(8, 2), default=0)
    profundidade: Mapped[float] = mapped_column(Numeric(8, 2), default=0)
    inteiro: Mapped[bool] = mapped_column(Boolean, default=False)
    onde: Mapped[str] = mapped_column(String(10), default="centro")
    recuo: Mapped[float] = mapped_column(Numeric(8, 2), default=40)
    preco: Mapped[float] = mapped_column(Numeric(12, 2), default=0)
    unidade: Mapped[str] = mapped_column(String(2), default="un")
    codigo: Mapped[str] = mapped_column(String(40), default="")
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)
    atualizado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
