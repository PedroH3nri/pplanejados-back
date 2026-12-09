"""Contratos dos dados fiscais da empresa."""

from datetime import datetime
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
    """Ajustes que o gerente salva: unidade de medida, lembrete padrão e meta do mês."""

    model_config = ConfigDict(extra="forbid")

    unidade_medida: Literal["mm", "cm"] = "mm"
    lembrete_agenda_min: Literal[30, 60, 90] | None = 60
    meta_mensal: Decimal | None = Field(default=None, ge=0, le=99_999_999, decimal_places=2)


class AjustesSaida(BaseModel):
    """Ajustes atuais da empresa (toda a equipe lê)."""

    model_config = ConfigDict(from_attributes=True)

    unidade_medida: str
    lembrete_agenda_min: int | None
    meta_mensal: Decimal | None


CHAVE_API = r"^sk-ant-[A-Za-z0-9_-]{20,250}$"
MODELO_IA = r"^claude-[a-z0-9.-]{1,52}$"


class ChaveIaEntrada(BaseModel):
    """Chave nova da API da Anthropic; só entra, nunca sai."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    chave: str = Field(pattern=CHAVE_API)


class ParametrosIaEntrada(BaseModel):
    """Modelo e limite por pessoa por dia; vazio volta ao padrão do servidor."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    modelo: str | None = Field(default=None, pattern=MODELO_IA)
    limite_dia: int | None = Field(default=None, ge=1, le=500)


class SituacaoIaSaida(BaseModel):
    """O que o cartão Inteligência artificial mostra; a chave em si nunca vem."""

    origem: Literal["app", "servidor", "nenhuma"]
    final: str | None
    cadastrada_por: str | None
    cadastrada_em: datetime | None
    chave_ilegivel: bool
    cifra_pronta: bool
    modelo: str | None
    modelo_padrao: str
    limite_dia: int | None
    limite_padrao: int
    usadas_hoje: int
    ultima_geracao: datetime | None


class ModeloIaSaida(BaseModel):
    """Um modelo que a chave pode usar."""

    id: str
    nome: str
