"""Fornecedor e os produtos que ele vende, com o código de cada um."""

import uuid
from decimal import Decimal

from sqlalchemy import JSON, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.banco import Base
from app.modules.catalogo.models import Produto
from app.shared.entidade import Entidade


class Fornecedor(Entidade, Base):
    """Empresa de quem a marcenaria compra (ou que presta serviço sob medida, como a marmoraria)."""

    __tablename__ = "fornecedor"

    razao_social: Mapped[str] = mapped_column(String(150))
    nome_fantasia: Mapped[str] = mapped_column(String(100))
    cnpj: Mapped[str] = mapped_column(String(14), unique=True)
    inscricao_estadual: Mapped[str | None] = mapped_column(String(20))
    contato: Mapped[str | None] = mapped_column(String(100))
    telefone: Mapped[str | None] = mapped_column(String(11))
    email: Mapped[str | None] = mapped_column(String(254))
    endereco: Mapped[str | None] = mapped_column(String(250))
    prazo_entrega_dias: Mapped[int | None] = mapped_column(Integer)
    pagamento: Mapped[str | None] = mapped_column(String(80))
    pedido_minimo: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    observacoes: Mapped[str | None] = mapped_column(Text)
    categorias: Mapped[list[str]] = mapped_column(JSON, default=list)
    # Serviço sob medida (marmoraria, vidraçaria): os pedidos saem do projeto, sem categorias.
    servico: Mapped[bool] = mapped_column(default=False, server_default="false")

    produtos: Mapped[list["ProdutoFornecedor"]] = relationship(
        back_populates="fornecedor", cascade="all, delete-orphan", lazy="selectin"
    )

    @property
    def cadastro_incompleto(self) -> bool:
        """Veio do cadastro rápido e ainda não tem as categorias que vende."""
        return not self.categorias and not self.servico


class ProdutoFornecedor(Base):
    """Produto que o fornecedor vende, com o código dele."""

    __tablename__ = "fornecedor_produto"
    __table_args__ = (
        UniqueConstraint("fornecedor_id", "produto_id", name="uq_fornecedor_produto"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    fornecedor_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("fornecedor.id", ondelete="CASCADE"), index=True
    )
    produto_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("produto.id"), index=True)
    codigo: Mapped[str | None] = mapped_column(String(40))

    fornecedor: Mapped[Fornecedor] = relationship(back_populates="produtos")
    produto: Mapped[Produto] = relationship(lazy="joined")
