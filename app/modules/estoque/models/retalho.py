"""Retalho: sobra de chapa do corte (a partir de 300 × 200 mm) que volta ao estoque."""

import enum
import uuid
from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.banco import Base
from app.shared.entidade import Entidade
from app.shared.enums import enum_texto


class SituacaoRetalho(enum.StrEnum):
    """Livre para o plano de corte, reservado numa ordem ou já usado."""

    LIVRE = "livre"
    RESERVADO = "reservado"
    USADO = "usado"


class Retalho(Entidade, Base):
    """Sobra de chapa com material, espessura, textura, medidas e de qual ordem veio."""

    __tablename__ = "retalho"
    __table_args__ = (CheckConstraint("largura > 0 AND altura > 0", name="medidas_validas"),)

    codigo: Mapped[str] = mapped_column(String(10), unique=True)
    material: Mapped[str] = mapped_column(String(12))
    espessura: Mapped[Decimal] = mapped_column(Numeric(5, 1))
    textura_id: Mapped[str] = mapped_column(String(40), default="padrao")
    largura: Mapped[int] = mapped_column(Integer)
    altura: Mapped[int] = mapped_column(Integer)
    origem: Mapped[str] = mapped_column(String(20))
    local: Mapped[str] = mapped_column(String(40), default="")
    situacao: Mapped[SituacaoRetalho] = mapped_column(
        enum_texto(SituacaoRetalho, 12), default=SituacaoRetalho.LIVRE, index=True
    )
    ordem_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("ordem_producao.id", use_alter=True), index=True
    )
