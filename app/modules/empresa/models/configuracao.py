"""Configuração da empresa (linha única): dados fiscais e ajustes que valem para a equipe."""

import enum
from decimal import Decimal

from sqlalchemy import Integer, Numeric, String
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
    """Dados fiscais e ajustes da empresa, criados com os padrões na primeira leitura."""

    __tablename__ = "configuracao_empresa"

    razao_social: Mapped[str | None] = mapped_column(String(150))
    cnpj: Mapped[str | None] = mapped_column(String(14))
    inscricao_estadual: Mapped[str | None] = mapped_column(String(20))
    uf: Mapped[str] = mapped_column(String(2), default="PR")
    regime_tributario: Mapped[RegimeTributario] = mapped_column(
        enum_texto(RegimeTributario, 20), default=RegimeTributario.SIMPLES
    )
    unidade_medida: Mapped[str] = mapped_column(String(2), default="mm", server_default="mm")
    lembrete_agenda_min: Mapped[int | None] = mapped_column(
        Integer, default=60, server_default="60"
    )
    meta_mensal: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    canal_gaveta_prof: Mapped[int] = mapped_column(Integer, default=8, server_default="8")
    canal_gaveta_alt: Mapped[int] = mapped_column(Integer, default=10, server_default="10")
