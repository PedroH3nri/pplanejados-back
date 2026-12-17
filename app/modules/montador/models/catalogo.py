"""Cadastros do montador no banco: texturas, puxadores, molduras, pedras e valores de custo."""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Numeric, String, Text, func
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
    lamina: Mapped[str] = mapped_column(String(10), default="fina", server_default="fina")
    espessuras: Mapped[str] = mapped_column(String(40), default="")
    adicional: Mapped[float | None] = mapped_column(Numeric(5, 2), nullable=True)
    foto: Mapped[str | None] = mapped_column(Text, nullable=True)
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
    foto: Mapped[str | None] = mapped_column(Text, nullable=True)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)
    atualizado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class MontadorModeloMoldura(Base):
    """Modelo de moldura das frentes; o 3D, a usinagem e o custo saem destas medidas."""

    __tablename__ = "montador_modelo_moldura"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    nome: Mapped[str] = mapped_column(String(80))
    desenho: Mapped[str] = mapped_column(String(10))
    larg: Mapped[float] = mapped_column(Numeric(8, 2), default=65)
    prof: Mapped[float] = mapped_column(Numeric(8, 2), default=4)
    perfil: Mapped[str] = mapped_column(String(10), default="reto")
    cantos: Mapped[str] = mapped_column(String(10), default="retos")
    raio: Mapped[float] = mapped_column(Numeric(8, 2), default=0)
    vao: Mapped[float] = mapped_column(Numeric(8, 2), default=20)
    filete: Mapped[float] = mapped_column(Numeric(8, 2), default=10)
    sentido: Mapped[str] = mapped_column(String(10), default="vertical")
    canal: Mapped[float] = mapped_column(Numeric(8, 2), default=8)
    passo: Mapped[float] = mapped_column(Numeric(8, 2), default=30)
    margem: Mapped[float] = mapped_column(Numeric(8, 2), default=0)
    miolo: Mapped[bool] = mapped_column(Boolean, default=False)
    usinagem: Mapped[float] = mapped_column(Numeric(12, 2), default=38)
    pintar: Mapped[bool] = mapped_column(Boolean, default=True)
    codigo: Mapped[str] = mapped_column(String(40), default="")
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)
    atualizado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class MontadorPedra(Base):
    """Pedra do tampo (marmoraria parceira): preço por m² e por recorte."""

    __tablename__ = "montador_pedra"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    nome: Mapped[str] = mapped_column(String(80))
    espessuras: Mapped[str] = mapped_column(String(40), default="20, 30")
    preco_m2: Mapped[float] = mapped_column(Numeric(12, 2))
    recorte: Mapped[float] = mapped_column(Numeric(12, 2), default=120)
    fornecedor: Mapped[str] = mapped_column(String(80), default="Marmoraria parceira")
    foto: Mapped[str | None] = mapped_column(Text, nullable=True)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)
    atualizado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class MontadorValor(Base):
    """Valor de custo da empresa (hora, frete, margens): só o gerente altera."""

    __tablename__ = "montador_valor"

    chave: Mapped[str] = mapped_column(String(30), primary_key=True)
    valor: Mapped[float] = mapped_column(Numeric(12, 2))
    atualizado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
