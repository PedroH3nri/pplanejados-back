import enum
import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.banco import Base
from app.modules.clientes.models import Cliente, Endereco
from app.modules.usuarios.models import Usuario
from app.shared.entidade import Entidade
from app.shared.enums import enum_texto


class TipoVisita(enum.StrEnum):
    """O que vai ser feito na casa do cliente."""

    MEDICAO = "medicao"
    VISITA = "visita"
    PROJETO = "projeto"
    MONTAGEM = "montagem"
    ENTREGA = "entrega"
    OUTRO = "outro"


class SituacaoVisita(enum.StrEnum):
    """Andamento: agendada, confirmada pelo cliente, feita, cliente faltou ou cancelada."""

    AGENDADA = "agendada"
    CONFIRMADA = "confirmada"
    FEITA = "feita"
    FALTOU = "faltou"
    CANCELADA = "cancelada"


ABERTAS = (SituacaoVisita.AGENDADA, SituacaoVisita.CONFIRMADA)
ROTULO_TIPO = {
    TipoVisita.MEDICAO: "Medição",
    TipoVisita.VISITA: "Visita",
    TipoVisita.PROJETO: "Apresentar projeto",
    TipoVisita.MONTAGEM: "Montagem",
    TipoVisita.ENTREGA: "Entrega",
    TipoVisita.OUTRO: "Compromisso",
}


class Visita(Entidade, Base):
    """Compromisso marcado no sistema com um cliente: quem vai, quando, quanto tempo e o relato."""

    __tablename__ = "visita"
    __table_args__ = (
        CheckConstraint("duracao_min >= 15 AND duracao_min <= 720", name="duracao_valida"),
    )

    cliente_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cliente.id"), index=True)
    endereco_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("endereco.id"))
    responsavel_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("usuario.id"), index=True)
    tipo: Mapped[TipoVisita] = mapped_column(enum_texto(TipoVisita, 12))
    inicio: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    duracao_min: Mapped[int] = mapped_column(Integer)
    lembrete_min: Mapped[int | None] = mapped_column(Integer)
    situacao: Mapped[SituacaoVisita] = mapped_column(
        enum_texto(SituacaoVisita, 12), default=SituacaoVisita.AGENDADA
    )
    relato: Mapped[str | None] = mapped_column(Text)
    encerrada_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    encerrada_por: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("usuario.id"))

    cliente: Mapped[Cliente] = relationship(lazy="joined")
    endereco: Mapped[Endereco | None] = relationship(lazy="joined")
    responsavel: Mapped[Usuario] = relationship(lazy="joined", foreign_keys=[responsavel_id])
