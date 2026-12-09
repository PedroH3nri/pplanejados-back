"""Forma de pagamento que a empresa aceita (Pix, cartão, boleto...), com taxa e prazo."""

from decimal import Decimal

from sqlalchemy import Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.banco import Base
from app.shared.entidade import Entidade


class FormaPagamento(Entidade, Base):
    """Forma de pagamento: só as ativas aparecem no orçamento e ao fechar a venda."""

    __tablename__ = "forma_pagamento"

    nome: Mapped[str] = mapped_column(String(40), unique=True)
    frase: Mapped[str] = mapped_column(String(60))
    ordem: Mapped[int] = mapped_column(Integer, default=0)
    ativa: Mapped[bool] = mapped_column(default=True)
    parcelas_max: Mapped[int] = mapped_column(Integer, default=1)
    taxa: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal(0))
    dias: Mapped[int] = mapped_column(Integer, default=0)
