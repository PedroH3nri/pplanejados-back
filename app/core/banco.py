"""Base do ORM: toda tabela dos módulos herda daqui (a sessão entra com a autenticação)."""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Base declarativa do SQLAlchemy para os models dos módulos."""
