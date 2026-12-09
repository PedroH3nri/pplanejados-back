"""Dados fiscais da empresa (linha única): razão social, CNPJ, IE, UF e regime tributário."""

import enum

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.banco import Base
from app.shared.entidade import Entidade
from app.shared.enums import enum_texto


class RegimeTributario(enum.StrEnum):
    """Regime da empresa; define se o ICMS usa CSOSN ou CST e como saem PIS e COFINS."""

    SIMPLES = "simples"
    SIMPLES_EXCESSO = "simples_excesso"
    PRESUMIDO = "presumido"
    REAL = "real"


class ConfiguracaoEmpresa(Entidade, Base):
    """Dados fiscais da empresa, criados com os padrões na primeira leitura."""

    __tablename__ = "configuracao_empresa"

    razao_social: Mapped[str | None] = mapped_column(String(150))
    cnpj: Mapped[str | None] = mapped_column(String(14))
    inscricao_estadual: Mapped[str | None] = mapped_column(String(20))
    uf: Mapped[str] = mapped_column(String(2), default="PR")
    regime_tributario: Mapped[RegimeTributario] = mapped_column(
        enum_texto(RegimeTributario, 20), default=RegimeTributario.SIMPLES
    )
