"""Orçamento aberto para um endereço do cliente, com cômodos, medidas, fotos e materiais."""

import enum
import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    JSON,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.banco import Base
from app.modules.clientes.models import Cliente, Endereco
from app.modules.usuarios.models import Usuario
from app.modules.vendas.models import FormaPagamento
from app.shared.entidade import Entidade, agora_utc
from app.shared.enums import enum_texto


class SituacaoOrcamento(enum.StrEnum):
    """Situação do orçamento: só o rascunho muda livremente."""

    RASCUNHO = "rascunho"
    ENVIADO = "enviado"
    APROVADO = "aprovado"
    RECUSADO = "recusado"
    CANCELADO = "cancelado"


class Orcamento(Entidade, Base):
    """Orçamento (ORC-AAAA-NNN) de um cliente para um dos endereços dele."""

    __tablename__ = "orcamento"

    codigo: Mapped[str] = mapped_column(String(16), unique=True)
    cliente_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cliente.id"), index=True)
    endereco_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("endereco.id"), index=True)
    vendedor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("usuario.id"), index=True)
    visita_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("visita.id"), index=True)
    situacao: Mapped[SituacaoOrcamento] = mapped_column(
        enum_texto(SituacaoOrcamento, 12), default=SituacaoOrcamento.RASCUNHO
    )
    versao: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    desconto_pct: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), default=Decimal(0), server_default="0"
    )
    indicacao_pct: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), default=Decimal(0), server_default="0"
    )
    prazo_dias: Mapped[int] = mapped_column(Integer, default=35, server_default="35")
    validade_dias: Mapped[int] = mapped_column(Integer, default=15, server_default="15")
    enviado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    aprovacao_pedida_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    aprovado_por_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("usuario.id"))
    aprovado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    aprovacao_assinatura: Mapped[str | None] = mapped_column(String(64))

    cliente: Mapped[Cliente] = relationship(lazy="joined")
    endereco: Mapped[Endereco] = relationship(lazy="joined")
    vendedor: Mapped[Usuario] = relationship(lazy="joined", foreign_keys=[vendedor_id])
    comodos: Mapped[list["Comodo"]] = relationship(
        back_populates="orcamento",
        order_by="Comodo.ordem",
        lazy="selectin",
        primaryjoin="and_(Comodo.orcamento_id == Orcamento.id, Comodo.ativo.is_(True))",
        viewonly=True,
    )
    pagamentos: Mapped[list["PagamentoOrcamento"]] = relationship(
        order_by="PagamentoOrcamento.ordem", lazy="selectin", cascade="all, delete-orphan"
    )


class Comodo(Entidade, Base):
    """Cômodo do orçamento: tipo, identificação, o que o cliente pediu e materiais escolhidos."""

    __tablename__ = "comodo_orcamento"

    orcamento_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("orcamento.id"), index=True)
    ordem: Mapped[int] = mapped_column(Integer, default=0)
    tipo: Mapped[str | None] = mapped_column(String(30))
    identificacao: Mapped[str | None] = mapped_column(String(60))
    pedido: Mapped[str | None] = mapped_column(Text)
    combinacao: Mapped[str | None] = mapped_column(String(300))
    material_caixa: Mapped[str | None] = mapped_column(String(60))
    material_portas: Mapped[str | None] = mapped_column(String(60))
    material_puxador: Mapped[str | None] = mapped_column(String(60))
    material_tampo: Mapped[str | None] = mapped_column(String(60))
    planta: Mapped[dict | None] = mapped_column(JSON)

    orcamento: Mapped[Orcamento] = relationship(viewonly=True)
    medidas: Mapped[list["MedidaComodo"]] = relationship(
        order_by="MedidaComodo.ordem", lazy="selectin", cascade="all, delete-orphan"
    )
    fotos: Mapped[list["FotoComodo"]] = relationship(
        order_by="FotoComodo.criado_em",
        lazy="selectin",
        primaryjoin="and_(FotoComodo.comodo_id == Comodo.id, FotoComodo.ativo.is_(True))",
        viewonly=True,
    )


class MedidaComodo(Base):
    """Medida tirada na obra, sempre guardada em milímetros (cm é só exibição)."""

    __tablename__ = "medida_comodo"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    comodo_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("comodo_orcamento.id"), index=True)
    ordem: Mapped[int] = mapped_column(Integer, default=0)
    onde: Mapped[str] = mapped_column(String(80), default="")
    largura: Mapped[int | None] = mapped_column(Integer)
    altura: Mapped[int | None] = mapped_column(Integer)
    profundidade: Mapped[int | None] = mapped_column(Integer)


class FotoComodo(Entidade, Base):
    """Foto do cômodo; o arquivo fica fora do banco, com nome aleatório."""

    __tablename__ = "foto_comodo"

    comodo_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("comodo_orcamento.id"), index=True)
    arquivo: Mapped[str] = mapped_column(String(60))


class PagamentoOrcamento(Base):
    """Linha da condição de pagamento proposta: forma, valor e parcelas."""

    __tablename__ = "pagamento_orcamento"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    orcamento_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("orcamento.id"), index=True)
    ordem: Mapped[int] = mapped_column(Integer, default=0)
    forma_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("forma_pagamento.id"))
    valor: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    parcelas: Mapped[int] = mapped_column(Integer, default=1)

    forma: Mapped[FormaPagamento] = relationship(lazy="joined")


class VersaoOrcamento(Base):
    """Proposta como foi enviada ao cliente (itens, valores e pagamento congelados)."""

    __tablename__ = "versao_orcamento"
    __table_args__ = (UniqueConstraint("orcamento_id", "numero"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    orcamento_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("orcamento.id"), index=True)
    numero: Mapped[int] = mapped_column(Integer)
    dados: Mapped[dict] = mapped_column(JSON)
    enviado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora_utc)
    enviado_por: Mapped[uuid.UUID] = mapped_column(ForeignKey("usuario.id"))
