"""Retratos congelados do orçamento, a biblioteca de móveis salvos, estilos e ambientes salvos."""

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.banco import Base


class MontadorRetrato(Base):
    """Versão congelada de um item do orçamento; imutável (editar cria a versão seguinte)."""

    __tablename__ = "montador_retrato"
    __table_args__ = (UniqueConstraint("orcamento", "item", "versao"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    orcamento: Mapped[str] = mapped_column(String(20), index=True)
    item: Mapped[int] = mapped_column(Integer)
    versao: Mapped[int] = mapped_column(Integer)
    nome: Mapped[str] = mapped_column(String(80))
    ambiente: Mapped[str] = mapped_column(String(80))
    comodo_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("comodo_orcamento.id"), index=True, nullable=True
    )
    removido_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    quantidade: Mapped[int] = mapped_column(Integer)
    medidas: Mapped[str] = mapped_column(String(60))
    pedido: Mapped[dict] = mapped_column(JSON)
    calculo: Mapped[dict] = mapped_column(JSON)
    preco_unitario: Mapped[float] = mapped_column(Numeric(14, 2))
    custo_unitario: Mapped[float] = mapped_column(Numeric(14, 2))
    margem_final: Mapped[float] = mapped_column(Numeric(6, 2))
    foto: Mapped[str | None] = mapped_column(Text, nullable=True)
    autor: Mapped[str] = mapped_column(String(80))
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class MontadorMovelSalvo(Base):
    """Móvel da biblioteca: ponto de partida de "Usar móvel salvo" (o original não muda)."""

    __tablename__ = "montador_movel_salvo"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    nome: Mapped[str] = mapped_column(String(80))
    orcamento: Mapped[str | None] = mapped_column(String(20), nullable=True)
    dados: Mapped[dict] = mapped_column(JSON)
    elementos: Mapped[int] = mapped_column(Integer)
    ambiente: Mapped[str] = mapped_column(String(40), default="Outros", server_default="Outros")
    medidas: Mapped[str] = mapped_column(String(60), default="", server_default="")
    preco: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    usos: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    foto: Mapped[str | None] = mapped_column(Text, nullable=True)
    autor: Mapped[str] = mapped_column(String(80))
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class MontadorModeloMovel(Base):
    """Modelo de móvel da empresa: guarda as regras (elementos relativos ao canto), não a medida."""

    __tablename__ = "montador_modelo_movel"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    nome: Mapped[str] = mapped_column(String(80))
    largura: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    altura: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    profundidade: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    dados: Mapped[dict] = mapped_column(JSON)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    autor: Mapped[str] = mapped_column(String(80))
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class MontadorEstilo(Base):
    """Estilo do cadastro do montador; os padrões ficam no código e uma linha aqui os substitui."""

    __tablename__ = "montador_estilo"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    nome: Mapped[str] = mapped_column(String(80))
    dados: Mapped[dict] = mapped_column(JSON)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    atualizado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class MontadorAmbiente(Base):
    """Ambiente salvo: planta e móveis juntos, com nome, tipo de cômodo, estilo e versão."""

    __tablename__ = "montador_ambiente"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    nome: Mapped[str] = mapped_column(String(80))
    tipo: Mapped[str] = mapped_column(String(20), index=True)
    estilo: Mapped[str] = mapped_column(String(40))
    orcamento: Mapped[str | None] = mapped_column(String(20), nullable=True)
    comodo: Mapped[str | None] = mapped_column(String(80), nullable=True)
    versao: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    dados: Mapped[dict] = mapped_column(JSON)
    moveis: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    ativo: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    autor: Mapped[str] = mapped_column(String(80))
    atualizado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class MontadorFotoObra(Base):
    """Foto da obra com o móvel (AR ou instalado), guardada no item do orçamento. Sem IA."""

    __tablename__ = "montador_foto_obra"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    orcamento: Mapped[str] = mapped_column(String(20), index=True)
    item: Mapped[int] = mapped_column(Integer)
    legenda: Mapped[str] = mapped_column(String(120), default="")
    foto: Mapped[str] = mapped_column(Text)
    autor: Mapped[str] = mapped_column(String(80))
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class MontadorRender(Base):
    """Imagem do modo render (path tracing no navegador) que vai na folha da proposta do item."""

    __tablename__ = "montador_render"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    orcamento: Mapped[str] = mapped_column(String(20), index=True)
    item: Mapped[int] = mapped_column(Integer)
    imagem: Mapped[str] = mapped_column(Text)
    luz: Mapped[str] = mapped_column(String(10), default="dia")
    legenda: Mapped[str] = mapped_column(String(120), default="")
    autor: Mapped[str] = mapped_column(String(80))
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
