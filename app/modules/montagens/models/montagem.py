"""Montagem (MT-AAAA-NNN) na casa do cliente, da entrega dos móveis até a vistoria, e as fotos."""

import uuid
from datetime import date, datetime

from sqlalchemy import JSON, CheckConstraint, Date, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.banco import Base
from app.modules.equipe.models import Equipe
from app.modules.producao.models import OrdemProducao
from app.modules.vendas.models import Venda
from app.shared.entidade import Entidade

PASSOS_MONTAGEM = ("Entrega", "Montagem", "Ajustes", "Vistoria", "Entregue")
ENTREGUE = len(PASSOS_MONTAGEM) - 1


class Montagem(Entidade, Base):
    """Montagem de uma venda: passo atual, equipe, próximo compromisso e datas de cada passo."""

    __tablename__ = "montagem"
    __table_args__ = (CheckConstraint("etapa >= 0 AND etapa <= 4", name="etapa_valida"),)

    codigo: Mapped[str] = mapped_column(String(16), unique=True)
    ordem_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ordem_producao.id"), unique=True)
    venda_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("venda.id"), index=True)
    etapa: Mapped[int] = mapped_column(Integer, default=0)
    equipe_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("equipe.id"), index=True)
    proximo_em: Mapped[date | None] = mapped_column(Date)
    proximo_nota: Mapped[str | None] = mapped_column(String(80))
    passos: Mapped[dict] = mapped_column(JSON, default=dict)
    concluida_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)

    ordem: Mapped[OrdemProducao] = relationship(lazy="joined")
    venda: Mapped[Venda] = relationship(lazy="joined")
    equipe: Mapped[Equipe | None] = relationship(lazy="joined")
    fotos: Mapped[list["FotoMontagem"]] = relationship(
        back_populates="montagem", order_by="FotoMontagem.criado_em", lazy="selectin"
    )


class FotoMontagem(Entidade, Base):
    """Foto tirada na montagem; o portfólio do site escolhe entre elas."""

    __tablename__ = "foto_montagem"

    montagem_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("montagem.id"), index=True)
    arquivo: Mapped[str] = mapped_column(String(60))

    montagem: Mapped[Montagem] = relationship(back_populates="fotos")
