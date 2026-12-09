"""Ordem de produção da marcenaria, chapas reservadas e pedidos de tampo à marmoraria."""

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import JSON, CheckConstraint, Date, DateTime, ForeignKey, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.banco import Base
from app.modules.catalogo.models import Produto
from app.modules.estoque.models import Retalho
from app.modules.vendas.models import Venda
from app.shared.entidade import Entidade

ETAPAS_ORDEM = (
    "Separar material",
    "Corte",
    "Fita de borda",
    "Usinagem",
    "Pré-montagem",
    "Embalagem",
    "Pronto para entrega",
)
ETAPAS_MARMORARIA = (
    "Projeto enviado",
    "Gabarito na obra",
    "Em produção",
    "Instalação",
    "Instalado",
)


class OrdemProducao(Entidade, Base):
    """Ordem (OP-AAAA-NNNN) de uma venda: móveis, etapa atual, horas e o que falta comprar."""

    __tablename__ = "ordem_producao"
    __table_args__ = (CheckConstraint("etapa >= 0 AND etapa <= 6", name="etapa_valida"),)

    codigo: Mapped[str] = mapped_column(String(16), unique=True)
    venda_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("venda.id"), unique=True)
    etapa: Mapped[int] = mapped_column(Integer, default=0)
    horas: Mapped[Decimal] = mapped_column(Numeric(8, 1))
    pecas: Mapped[int] = mapped_column(Integer)
    entrega_prevista: Mapped[date] = mapped_column(Date, index=True)
    moveis: Mapped[list] = mapped_column(JSON)
    a_comprar: Mapped[list] = mapped_column(JSON)
    pedidos: Mapped[list] = mapped_column(JSON)
    concluida_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    venda: Mapped[Venda] = relationship(lazy="joined")
    reservas: Mapped[list["ReservaOrdem"]] = relationship(
        back_populates="ordem", cascade="all, delete-orphan", lazy="selectin"
    )
    marmoraria: Mapped[list["PedidoMarmoraria"]] = relationship(
        back_populates="ordem", order_by="PedidoMarmoraria.codigo", lazy="selectin"
    )


class ReservaOrdem(Base):
    """Chapa do estoque ou retalho separado para a ordem; baixa ao concluir o corte."""

    __tablename__ = "reserva_ordem"
    __table_args__ = (CheckConstraint("quantidade > 0", name="quantidade_positiva"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    ordem_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ordem_producao.id"), index=True)
    produto_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("produto.id"), index=True)
    retalho_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("retalho.id"), index=True)
    quantidade: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    baixada_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    ordem: Mapped[OrdemProducao] = relationship(back_populates="reservas")
    produto: Mapped[Produto | None] = relationship(lazy="joined")
    retalho: Mapped[Retalho | None] = relationship(lazy="joined")


class PedidoMarmoraria(Entidade, Base):
    """Tampo de pedra (MAR-AAAA-NNN) pedido à marmoraria parceira, com o projeto e a etapa."""

    __tablename__ = "pedido_marmoraria"
    __table_args__ = (CheckConstraint("etapa >= 0 AND etapa <= 4", name="etapa_valida"),)

    codigo: Mapped[str] = mapped_column(String(16), unique=True)
    ordem_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ordem_producao.id"), index=True)
    titulo: Mapped[str] = mapped_column(String(200))
    quantidade: Mapped[int] = mapped_column(Integer, default=1)
    pedido: Mapped[dict] = mapped_column(JSON)
    etapa: Mapped[int] = mapped_column(Integer, default=0)
    instalado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    ordem: Mapped[OrdemProducao] = relationship(back_populates="marmoraria", lazy="joined")
