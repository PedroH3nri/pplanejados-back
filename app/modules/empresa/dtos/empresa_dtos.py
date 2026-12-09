"""Contratos dos dados fiscais da empresa."""

from decimal import Decimal

from pydantic import BaseModel, ConfigDict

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
