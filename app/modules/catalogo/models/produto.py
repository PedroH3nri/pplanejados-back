"""Produto que a marcenaria compra e usa: chapa, fita, ferragem, iluminação, puxador."""

import uuid
from decimal import Decimal

from sqlalchemy import JSON, CheckConstraint, ForeignKey, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.banco import Base
from app.modules.catalogo.models.categoria import CategoriaProduto, Unidade
from app.shared.entidade import Entidade
from app.shared.enums import enum_texto


class Produto(Entidade, Base):
    """Item de estoque com custo médio das notas; a chapa guarda o próprio tamanho."""

    __tablename__ = "produto"
    __table_args__ = (
        CheckConstraint("perda_percentual >= 0 AND perda_percentual <= 50", name="perda_valida"),
        CheckConstraint("custo_medio >= 0", name="custo_valido"),
        CheckConstraint("saldo >= 0", name="saldo_nao_negativo"),
        CheckConstraint("reservado >= 0", name="reservado_nao_negativo"),
    )

    codigo: Mapped[str] = mapped_column(String(30), unique=True)
    nome: Mapped[str] = mapped_column(String(120), unique=True)
    categoria_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("categoria_produto.id"), index=True)
    unidade: Mapped[Unidade] = mapped_column(enum_texto(Unidade, 5))
    compra_por: Mapped[str | None] = mapped_column(String(60))
    chapa_largura: Mapped[int | None] = mapped_column(Integer)
    chapa_altura: Mapped[int | None] = mapped_column(Integer)
    espessura: Mapped[Decimal | None] = mapped_column(Numeric(5, 1))
    uso_montador: Mapped[str | None] = mapped_column(String(80))
    # Para o plano de corte do montador: material da chapa e textura (cadastro do montador).
    material_chapa: Mapped[str | None] = mapped_column(String(12))
    textura_id: Mapped[str | None] = mapped_column(String(40))
    perda_percentual: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    estoque_minimo: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0"), server_default="0"
    )
    saldo: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0"), server_default="0")
    # Separado para ordens de produção (a Fábrica reserva e baixa); livre = saldo − reservado.
    reservado: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0"), server_default="0"
    )
    custo_medio: Mapped[Decimal] = mapped_column(
        Numeric(12, 4), default=Decimal("0"), server_default="0"
    )
    foto: Mapped[str | None] = mapped_column(String(80))
    ncm: Mapped[str | None] = mapped_column(String(8))
    cest: Mapped[str | None] = mapped_column(String(7))
    origem: Mapped[str] = mapped_column(String(1), default="0", server_default="0")
    unidade_tributavel: Mapped[str] = mapped_column(String(3), default="UN", server_default="UN")
    cfop: Mapped[str] = mapped_column(String(4), default="5102", server_default="5102")
    icms_cst: Mapped[str | None] = mapped_column(String(3))
    icms_aliquota: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), default=Decimal("18"), server_default="18"
    )
    ipi_cst: Mapped[str] = mapped_column(String(2), default="53", server_default="53")
    ipi_aliquota: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), default=Decimal("0"), server_default="0"
    )
    # Campos fiscais que o produto não herda da categoria.
    campos_proprios: Mapped[list[str]] = mapped_column(JSON, default=list)
    # Cadastro rápido (dentro do pedido ou da nota): falta conferir o resto.
    cadastro_incompleto: Mapped[bool] = mapped_column(default=False, server_default="false")

    categoria: Mapped[CategoriaProduto] = relationship(lazy="joined")

    @property
    def livre(self) -> Decimal:
        """Saldo que o plano de corte e as sugestões podem usar."""
        return self.saldo - self.reservado

    @property
    def abaixo_minimo(self) -> bool:
        """O livre está abaixo do estoque mínimo."""
        return self.livre < self.estoque_minimo
