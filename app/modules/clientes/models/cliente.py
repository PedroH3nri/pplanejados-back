import enum
import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.banco import Base
from app.modules.usuarios.models import Usuario
from app.shared.entidade import Entidade
from app.shared.enums import enum_texto


class TipoPessoa(enum.StrEnum):
    """Pessoa física ou jurídica."""

    PF = "PF"
    PJ = "PJ"


class Origem(enum.StrEnum):
    """Como o cliente chegou até a empresa."""

    CONFIGURADOR = "configurador"
    INDICACAO = "indicacao"
    INSTAGRAM = "instagram"
    GOOGLE = "google"
    WHATSAPP = "whatsapp"
    LOJA = "loja"
    OUTRO = "outro"


class Cliente(Entidade, Base):
    """Pessoa ou empresa atendida, do primeiro contato à montagem concluída."""

    __tablename__ = "cliente"
    __table_args__ = (Index("ix_cliente_vendedor_recente", "vendedor_id", "atualizado_em"),)

    tipo: Mapped[TipoPessoa] = mapped_column(enum_texto(TipoPessoa, 2))
    nome: Mapped[str] = mapped_column(String(200), index=True)
    documento: Mapped[str | None] = mapped_column(String(14), unique=True)
    telefone: Mapped[str] = mapped_column(String(11), index=True)
    email: Mapped[str | None] = mapped_column(String(254))
    origem: Mapped[Origem] = mapped_column(enum_texto(Origem, 20))
    vendedor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("usuario.id"), index=True)
    consentimento_contato_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    vendedor: Mapped[Usuario] = relationship(lazy="joined")
    enderecos: Mapped[list["Endereco"]] = relationship(
        back_populates="cliente", order_by="Endereco.criado_em", lazy="selectin"
    )


class Endereco(Entidade, Base):
    """Endereço de obra de um cliente."""

    __tablename__ = "endereco"

    cliente_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cliente.id"), index=True)
    apelido: Mapped[str | None] = mapped_column(String(60))
    cep: Mapped[str] = mapped_column(String(8))
    logradouro: Mapped[str] = mapped_column(String(200))
    numero: Mapped[str] = mapped_column(String(20))
    complemento: Mapped[str | None] = mapped_column(String(100))
    bairro: Mapped[str] = mapped_column(String(100))
    cidade: Mapped[str] = mapped_column(String(100))
    uf: Mapped[str] = mapped_column(String(2))

    cliente: Mapped[Cliente] = relationship(back_populates="enderecos")
