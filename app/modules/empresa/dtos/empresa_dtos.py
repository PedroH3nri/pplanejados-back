"""Contratos dos dados fiscais da empresa."""

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.modules.empresa.models import RegimeTributario
from app.shared.campos import Cnpj, Uf, texto


class DadosFiscaisEntrada(BaseModel):
    """Tudo o que o cartão Dados fiscais da empresa salva de uma vez."""

    model_config = ConfigDict(extra="forbid")

    razao_social: texto(150) | None = None
    cnpj: Cnpj | None = None
    inscricao_estadual: texto(20) | None = None
    uf: Uf = "PR"
    regime_tributario: RegimeTributario = RegimeTributario.SIMPLES


class DadosFiscaisSaida(BaseModel):
    """Dados fiscais atuais, com o que o regime define para os produtos."""

    model_config = ConfigDict(from_attributes=True)

    razao_social: str | None
    cnpj: str | None
    inscricao_estadual: str | None
    uf: str
    regime_tributario: RegimeTributario
    icms_por: str
    pis: Decimal | None
    cofins: Decimal | None


class AjustesEntrada(BaseModel):
    """Ajustes que o gerente salva: unidade, lembrete, meta do mês e canal da gaveta."""

    model_config = ConfigDict(extra="forbid")

    unidade_medida: Literal["mm", "cm"] = "mm"
    lembrete_agenda_min: Literal[30, 60, 90] | None = 60
    meta_mensal: Decimal | None = Field(default=None, ge=0, le=99_999_999, decimal_places=2)
    canal_gaveta_prof: int = Field(default=8, ge=4, le=10)
    canal_gaveta_alt: int = Field(default=10, ge=5, le=30)


class AjustesSaida(BaseModel):
    """Ajustes atuais da empresa (toda a equipe lê)."""

    model_config = ConfigDict(from_attributes=True)

    unidade_medida: str
    lembrete_agenda_min: int | None
    meta_mensal: Decimal | None
    canal_gaveta_prof: int
    canal_gaveta_alt: int
