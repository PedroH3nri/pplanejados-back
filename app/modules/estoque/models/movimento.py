"""Movimento de estoque: a única forma de o saldo de um produto mudar."""

import enum
import uuid
from decimal import Decimal

from sqlalchemy import ForeignKey, Index, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.banco import Base
from app.modules.catalogo.models import Produto
from app.modules.usuarios.models import Usuario
from app.shared.entidade import Entidade
from app.shared.enums import enum_texto


class TipoMovimento(enum.StrEnum):
    """Por que o saldo mudou."""

    ENTRADA = "entrada"
    ESTORNO = "estorno"
    AJUSTE = "ajuste"
    BAIXA = "baixa"


class MovimentoEstoque(Entidade, Base):
    """Entrada, estorno ou ajuste de um produto, com o saldo depois do movimento."""

    __tablename__ = "movimento_estoque"
    __table_args__ = (Index("ix_movimento_produto_recente", "produto_id", "criado_em"),)

    produto_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("produto.id"))
    tipo: Mapped[TipoMovimento] = mapped_column(enum_texto(TipoMovimento, 20))
    quantidade: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    saldo_depois: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    nota_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("nota_entrada.id"), index=True)
    referencia: Mapped[str | None] = mapped_column(String(300))

    produto: Mapped[Produto] = relationship(lazy="joined")
    autor: Mapped[Usuario | None] = relationship(
        primaryjoin="MovimentoEstoque.criado_por == Usuario.id",
        foreign_keys="MovimentoEstoque.criado_por",
        lazy="joined",
        viewonly=True,
    )
