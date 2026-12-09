"""Categoria de produto: unidade, perda, margem e fiscal padrão que os produtos herdam."""

import enum
from decimal import Decimal

from sqlalchemy import CheckConstraint, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.banco import Base
from app.shared.entidade import Entidade
from app.shared.enums import enum_texto


class Unidade(enum.StrEnum):
    """Unidade de estoque: chapa, metro, metro quadrado, unidade ou par."""

    CHAPA = "ch"
    METRO = "m"
    M2 = "m2"
    UNIDADE = "un"
    PAR = "par"


class CategoriaProduto(Entidade, Base):
    """Linha de produtos (Chapas, Fitas, Ferragens...); todo produto tem uma.

    Unidade, perda e margem só preenchem produtos novos. O fiscal (com NCM) vale para os
    produtos campo a campo, menos os campos que o produto tem como próprios.
    """

    __tablename__ = "categoria_produto"
    __table_args__ = (
        CheckConstraint("perda_percentual >= 0 AND perda_percentual <= 50", name="perda_valida"),
    )

    chave: Mapped[str] = mapped_column(String(40), unique=True)
    nome: Mapped[str] = mapped_column(String(60), unique=True)
    descricao: Mapped[str | None] = mapped_column(String(160))
    unidade: Mapped[Unidade] = mapped_column(enum_texto(Unidade, 5))
    perda_percentual: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    margem_padrao: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    ncm: Mapped[str | None] = mapped_column(String(8))
    cest: Mapped[str | None] = mapped_column(String(7))
    origem: Mapped[str] = mapped_column(String(1), default="0", server_default="0")
    unidade_tributavel: Mapped[str | None] = mapped_column(String(3))
    cfop: Mapped[str] = mapped_column(String(4), default="5102", server_default="5102")
    icms_cst: Mapped[str | None] = mapped_column(String(3))
    icms_aliquota: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), default=Decimal("18"), server_default="18"
    )
    ipi_cst: Mapped[str] = mapped_column(String(2), default="53", server_default="53")
    ipi_aliquota: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), default=Decimal("0"), server_default="0"
    )

    @property
    def tem_fiscal(self) -> bool:
        """A categoria só passa fiscal para os produtos depois de ter NCM."""
        return bool(self.ncm)
