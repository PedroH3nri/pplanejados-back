"""Banco: base do ORM de todos os módulos, motor e uma sessão por requisição."""

from collections.abc import Iterator

from sqlalchemy import MetaData, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings

NOMES_DE_RESTRICAO = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """Base declarativa do SQLAlchemy para os models dos módulos."""

    metadata = MetaData(naming_convention=NOMES_DE_RESTRICAO)


engine = create_engine(settings.database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(engine, expire_on_commit=False)


def obter_sessao() -> Iterator[Session]:
    """Abre uma sessão por requisição e garante que ela seja fechada."""
    with SessionLocal() as sessao:
        yield sessao
