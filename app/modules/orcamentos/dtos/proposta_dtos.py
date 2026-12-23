"""Contratos da proposta: desconto, indicação, prazo, validade, pagamento, aprovação e versões."""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from app.modules.orcamentos.models import SituacaoOrcamento

Porcento = Annotated[Decimal, Field(ge=0, le=50, max_digits=5, decimal_places=2)]
Dinheiro = Annotated[Decimal, Field(ge=0, le=10_000_000, max_digits=10, decimal_places=2)]


class PagamentoEntrada(BaseModel):
    """Linha da condição de pagamento: forma, valor e parcelas."""

    model_config = ConfigDict(extra="forbid")

    forma_id: uuid.UUID
    valor: Dinheiro
    parcelas: Annotated[int, Field(ge=1, le=48)] = 1


class PropostaAtualizar(BaseModel):
    """Campos da proposta que mudaram; pagamentos vêm sempre completos."""

    model_config = ConfigDict(extra="forbid")

    desconto_pct: Porcento | None = None
    indicacao_pct: Annotated[Decimal, Field(ge=0, le=10, max_digits=4, decimal_places=2)] | None = (
        None
    )
    prazo_dias: Annotated[int, Field(ge=1, le=365)] | None = None
    validade_dias: Annotated[int, Field(ge=1, le=90)] | None = None
    pagamentos: Annotated[list[PagamentoEntrada], Field(max_length=6)] | None = None


class PagamentoSaida(BaseModel):
    """Linha de pagamento com a taxa da forma e quando o dinheiro cai."""

    forma_id: uuid.UUID
    forma: str
    frase: str
    valor: float
    parcelas: int
    taxa_pct: float
    taxa: float
    dias: int


class VersaoResumo(BaseModel):
    """Versão enviada ao cliente: número, quando e por quanto."""

    numero: int
    enviado_em: datetime
    total: float


class PropostaSaida(BaseModel):
    """Resumo da proposta; custo, lucro e margem só para quem vê custos."""

    versao: int
    situacao: SituacaoOrcamento
    itens: int
    desconto_pct: float
    indicacao_pct: float
    prazo_dias: int
    validade_dias: int
    validade_ate: date
    subtotal: float
    desconto: float
    total: float
    indicacao: float
    custo: float | None
    taxas: float | None
    lucro: float | None
    margem: float | None
    margem_minima: float
    desconto_maximo: float
    pagamentos: list[PagamentoSaida]
    soma_pagamentos: float
    falta: float
    desconto_alto: bool
    margem_baixa: bool
    precisa_aprovacao: bool
    aprovado: bool
    aprovacao_pedida_em: datetime | None
    aprovado_por: str | None
    pendencias: list[str]
    enviado_em: datetime | None
    versoes: list[VersaoResumo]


class VersaoDetalhe(BaseModel):
    """Proposta congelada de uma versão enviada."""

    numero: int
    enviado_em: datetime
    dados: dict
