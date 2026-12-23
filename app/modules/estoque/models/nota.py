"""Nota fiscal de compra e os itens que deram entrada no estoque."""

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.banco import Base
from app.modules.catalogo.models import Produto
from app.modules.fornecedores.models import Fornecedor
from app.modules.usuarios.models import Usuario
from app.shared.entidade import Entidade


class NotaEntrada(Entidade, Base):
    """Nota fiscal de compra lançada no estoque; não se edita, se estorna."""

    __tablename__ = "nota_entrada"
    __table_args__ = (
        UniqueConstraint("fornecedor_id", "numero", "serie", name="uq_nota_do_fornecedor"),
        CheckConstraint("frete >= 0", name="frete_valido"),
    )

    fornecedor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("fornecedor.id"), index=True)
    numero: Mapped[int] = mapped_column(Integer)
    serie: Mapped[str] = mapped_column(String(3))
    chave: Mapped[str | None] = mapped_column(String(44), unique=True)
    emissao: Mapped[date] = mapped_column(Date, index=True)
    frete: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    total_produtos: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    total: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    pedido_compra_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("pedido_compra.id"), index=True
    )
    observacoes: Mapped[str | None] = mapped_column(String(500))
    estornada_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    motivo_estorno: Mapped[str | None] = mapped_column(String(300))

    fornecedor: Mapped[Fornecedor] = relationship(lazy="joined")
    autor: Mapped[Usuario | None] = relationship(
        primaryjoin="NotaEntrada.criado_por == Usuario.id",
        foreign_keys="NotaEntrada.criado_por",
        lazy="joined",
        viewonly=True,
    )
    itens: Mapped[list["ItemNota"]] = relationship(
        back_populates="nota",
        cascade="all, delete-orphan",
        order_by="ItemNota.ordem",
        lazy="selectin",
    )


class ItemNota(Base):
    """Produto da nota: quantidade, custo da nota e custo com o frete rateado."""

    __tablename__ = "nota_entrada_item"
    __table_args__ = (
        CheckConstraint("quantidade > 0", name="quantidade_valida"),
        CheckConstraint("custo_unitario >= 0", name="custo_valido"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    nota_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("nota_entrada.id", ondelete="CASCADE"), index=True
    )
    ordem: Mapped[int] = mapped_column(Integer)
    produto_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("produto.id"), index=True)
    quantidade: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    custo_unitario: Mapped[Decimal] = mapped_column(Numeric(12, 4))
    frete_rateado: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    custo_efetivo: Mapped[Decimal] = mapped_column(Numeric(12, 4))

    nota: Mapped[NotaEntrada] = relationship(back_populates="itens")
    produto: Mapped[Produto] = relationship(lazy="joined")
