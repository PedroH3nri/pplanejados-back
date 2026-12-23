"""Avaliação do cliente depois da montagem: link privado, resposta, autorização e moderação."""

import enum
import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.banco import Base
from app.modules.montagens.models import Montagem
from app.shared.entidade import Entidade
from app.shared.enums import enum_texto


class SituacaoAvaliacao(enum.StrEnum):
    """Do link enviado até a publicação no site."""

    AGUARDANDO = "aguardando"
    APROVAR = "aprovar"
    PUBLICADA = "publicada"
    ARQUIVADA = "arquivada"


class Avaliacao(Entidade, Base):
    """Uma avaliação por montagem; o link guarda só o hash do token e vale 30 dias."""

    __tablename__ = "avaliacao"
    __table_args__ = (CheckConstraint("nota IS NULL OR (nota >= 1 AND nota <= 5)", name="nota"),)

    montagem_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("montagem.id"), unique=True)
    situacao: Mapped[SituacaoAvaliacao] = mapped_column(
        enum_texto(SituacaoAvaliacao, 12), default=SituacaoAvaliacao.AGUARDANDO, index=True
    )
    token_hash: Mapped[str | None] = mapped_column(String(64), unique=True)
    enviado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expira_em: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    envios: Mapped[int] = mapped_column(Integer, default=1)
    nota: Mapped[int | None] = mapped_column(Integer)
    texto: Mapped[str | None] = mapped_column(Text)
    autoriza_publicar: Mapped[bool] = mapped_column(default=False)
    nome_publico: Mapped[str | None] = mapped_column(String(60))
    bairro: Mapped[str | None] = mapped_column(String(100))
    respondida_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    moderada_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    moderada_por: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("usuario.id"))

    montagem: Mapped[Montagem] = relationship(lazy="joined")
