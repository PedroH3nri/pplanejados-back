"""Pedido de compra feito a um fornecedor e os itens pedidos."""

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.banco import Base
from app.modules.catalogo.models import Produto
from app.modules.fornecedores.models import Fornecedor
from app.shared.entidade import Entidade


class PedidoCompra(Entidade, Base):
    """Pedido feito a um fornecedor (PC-AAAA-NNN), para controlar o que está a caminho."""

    __tablename__ = "pedido_compra"
    __table_args__ = (
        CheckConstraint("frete >= 0", name="frete_valido"),
        CheckConstraint("entrega_prevista >= pedido_em", name="entrega_depois_do_pedido"),
    )

    codigo: Mapped[str] = mapped_column(String(16), unique=True)
    fornecedor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("fornecedor.id"), index=True)
    pedido_em: Mapped[date] = mapped_column(Date)
    entrega_prevista: Mapped[date] = mapped_column(Date, index=True)
    frete: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0"))
    observacoes: Mapped[str | None] = mapped_column(String(500))
    encerrado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    motivo_encerramento: Mapped[str | None] = mapped_column(String(300))

    fornecedor: Mapped[Fornecedor] = relationship(lazy="joined")
    itens: Mapped[list["ItemPedidoCompra"]] = relationship(
        back_populates="pedido",
        cascade="all, delete-orphan",
        order_by="ItemPedidoCompra.ordem",
        lazy="selectin",
    )


class ItemPedidoCompra(Base):
    """Produto e quantidade pedidos; o custo previsto é só referência."""

    __tablename__ = "pedido_compra_item"
    __table_args__ = (CheckConstraint("quantidade > 0", name="quantidade_valida"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    pedido_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("pedido_compra.id", ondelete="CASCADE"), index=True
    )
    ordem: Mapped[int] = mapped_column(Integer)
    produto_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("produto.id"))
    quantidade: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    custo_previsto: Mapped[Decimal | None] = mapped_column(Numeric(12, 4))

    pedido: Mapped[PedidoCompra] = relationship(back_populates="itens")
    produto: Mapped[Produto] = relationship(lazy="joined")
