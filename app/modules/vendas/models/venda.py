"""Venda fechada a partir do orçamento aprovado pelo cliente, com as parcelas a receber."""

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, Integer, Numeric, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.banco import Base
from app.modules.clientes.models import Cliente
from app.modules.usuarios.models import Usuario
from app.modules.vendas.models.forma_pagamento import FormaPagamento
from app.shared.entidade import Entidade


class Venda(Entidade, Base):
    """Venda (VEN-AAAA-NNN): valor da versão aprovada, indicação e parcelas."""

    __tablename__ = "venda"

    codigo: Mapped[str] = mapped_column(String(16), unique=True)
    orcamento_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("orcamento.id"), unique=True)
    cliente_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cliente.id"), index=True)
    vendedor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("usuario.id"), index=True)
    negociacao_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("negociacao.id"))
    versao: Mapped[int] = mapped_column(Integer)
    valor: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    indicacao_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal(0))
    indicacao: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal(0))
    indicador: Mapped[str | None] = mapped_column(String(80))
    indicacao_paga_em: Mapped[date | None] = mapped_column(Date)
    indicacao_paga_por: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("usuario.id"))

    cliente: Mapped[Cliente] = relationship(lazy="joined")
    vendedor: Mapped[Usuario] = relationship(lazy="joined", foreign_keys=[vendedor_id])
    parcelas: Mapped[list["Parcela"]] = relationship(
        back_populates="venda", order_by="Parcela.ordem", lazy="selectin"
    )


class Parcela(Base):
    """Pagamento a receber de uma venda; o recebimento guarda quem registrou e o comprovante."""

    __tablename__ = "parcela"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    venda_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("venda.id"), index=True)
    ordem: Mapped[int] = mapped_column(Integer)
    forma_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("forma_pagamento.id"))
    numero: Mapped[int] = mapped_column(Integer, default=1)
    de: Mapped[int] = mapped_column(Integer, default=1)
    vencimento: Mapped[date] = mapped_column(Date, index=True)
    valor: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    recebida_em: Mapped[date | None] = mapped_column(Date, index=True)
    registrada_por: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("usuario.id"))
    registrada_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    comprovante: Mapped[str | None] = mapped_column(String(60))

    venda: Mapped[Venda] = relationship(back_populates="parcelas", lazy="joined")
    forma: Mapped[FormaPagamento] = relationship(lazy="joined")
