import enum
import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, Index, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.banco import Base
from app.modules.clientes.models import Cliente
from app.modules.usuarios.models import Usuario
from app.shared.entidade import Entidade
from app.shared.enums import enum_texto


class Etapa(enum.StrEnum):
    """Etapa do funil de negociação."""

    POSSIVEL_CLIENTE = "possivel_cliente"
    MEDICAO = "medicao"
    PROJETO_3D = "projeto_3d"
    PROPOSTA_ENVIADA = "proposta_enviada"
    GANHO = "ganho"
    PERDIDO = "perdido"


# Posição de cada etapa no funil; Perdido fica fora (a negociação para onde estava).
ORDEM_FUNIL = {
    Etapa.POSSIVEL_CLIENTE: 0,
    Etapa.MEDICAO: 1,
    Etapa.PROJETO_3D: 2,
    Etapa.PROPOSTA_ENVIADA: 3,
    Etapa.GANHO: 4,
}


class MotivoPerda(enum.StrEnum):
    """Motivos do relatório de perdas."""

    PRECO = "preco"
    CONCORRENTE = "concorrente"
    PRAZO = "prazo"
    DESISTIU = "desistiu"
    SEM_RESPOSTA = "sem_resposta"


class TipoInteracao(enum.StrEnum):
    """Contato com o cliente ou registro feito pelo sistema."""

    WHATSAPP = "whatsapp"
    LIGACAO = "ligacao"
    VISITA = "visita"
    EMAIL = "email"
    ETAPA = "etapa"
    SISTEMA = "sistema"


class Negociacao(Entidade, Base):
    """Oportunidade de venda de um cliente, que anda pelas etapas do funil."""

    __tablename__ = "negociacao"
    __table_args__ = (Index("ix_negociacao_vendedor_recente", "vendedor_id", "atualizado_em"),)

    cliente_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cliente.id"), index=True)
    vendedor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("usuario.id"), index=True)
    etapa: Mapped[Etapa] = mapped_column(
        enum_texto(Etapa, 20), default=Etapa.POSSIVEL_CLIENTE, server_default="possivel_cliente"
    )
    ambientes: Mapped[str] = mapped_column(String(200))
    valor_estimado: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    codigo_configurador: Mapped[str | None] = mapped_column(String(8), unique=True)
    pedido_configurador: Mapped[str | None] = mapped_column(Text)
    motivo_perda: Mapped[MotivoPerda | None] = mapped_column(enum_texto(MotivoPerda, 20))
    detalhe_perda: Mapped[str | None] = mapped_column(String(500))
    etapa_desde: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    etapa_maxima: Mapped[int] = mapped_column(Integer, default=0, server_default="0")

    cliente: Mapped[Cliente] = relationship(lazy="joined")
    vendedor: Mapped[Usuario] = relationship(lazy="joined")


class Interacao(Entidade, Base):
    """Contato registrado na negociação, com o próximo retorno combinado."""

    __tablename__ = "interacao"
    __table_args__ = (Index("ix_interacao_negociacao_recente", "negociacao_id", "criado_em"),)

    negociacao_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("negociacao.id"))
    usuario_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("usuario.id"))
    tipo: Mapped[TipoInteracao] = mapped_column(enum_texto(TipoInteracao, 12))
    nota: Mapped[str] = mapped_column(Text)
    proximo_retorno: Mapped[date | None] = mapped_column(Date)

    usuario: Mapped[Usuario] = relationship(lazy="joined")
