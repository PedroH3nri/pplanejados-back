"""Projeto do portfólio do site, feito com as fotos de uma montagem concluída."""

import uuid
from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.banco import Base
from app.modules.montagens.models import Montagem
from app.shared.entidade import Entidade

AMBIENTES_PORTFOLIO = (
    "Cozinhas",
    "Dormitórios",
    "Salas",
    "Gourmet",
    "Closets",
    "Banheiros",
    "Escritórios",
    "Lavanderias",
    "Outros",
)
ESTILOS_PORTFOLIO = ("Natural & acolhedor", "Urbano & marcante", "Leve & essencial")


class ProjetoPortfolio(Entidade, Base):
    """Título, ambiente, estilo, descrição e as fotos escolhidas (a primeira é a capa)."""

    __tablename__ = "projeto_portfolio"

    montagem_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("montagem.id"), index=True)
    titulo: Mapped[str] = mapped_column(String(80))
    ambiente: Mapped[str] = mapped_column(String(30), index=True)
    estilo: Mapped[str] = mapped_column(String(30))
    descricao: Mapped[str | None] = mapped_column(Text)
    fotos: Mapped[list] = mapped_column(JSON, default=list)
    publicado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)

    montagem: Mapped[Montagem] = relationship(lazy="joined")
