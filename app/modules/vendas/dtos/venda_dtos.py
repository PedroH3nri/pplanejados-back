"""Contratos do fechamento da venda, das parcelas e das indicações."""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.modules.clientes.dtos.cliente_dtos import PessoaResumo
from app.shared.campos import texto

Dinheiro = Annotated[Decimal, Field(gt=0, le=10_000_000, max_digits=10, decimal_places=2)]


class LinhaVenda(BaseModel):
    """Forma de pagamento da venda: valor, parcelas e primeiro vencimento."""

    model_config = ConfigDict(extra="forbid")

    forma_id: uuid.UUID
    valor: Dinheiro
    parcelas: Annotated[int, Field(ge=1, le=48)] = 1
    vencimento: date


class FecharVenda(BaseModel):
    """Como o cliente vai pagar a versão aprovada; quem indicou, se houver indicação."""

    model_config = ConfigDict(extra="forbid")

    linhas: Annotated[list[LinhaVenda], Field(min_length=1, max_length=6)]
    indicador: texto(80, 0) | None = None


class ParcelaSaida(BaseModel):
    """Pagamento a receber ou recebido, com a venda e o cliente."""

    id: uuid.UUID
    venda_id: uuid.UUID
    venda: str
    orcamento_id: uuid.UUID
    cliente: PessoaResumo
    forma: str
    descricao: str
    vencimento: date
    valor: float
    recebida_em: date | None
    tem_comprovante: bool
    situacao: Literal["recebida", "atrasada", "vence_hoje", "vence_logo", "a_vencer"]


class VendaSaida(BaseModel):
    """Venda com o andamento do dinheiro."""

    id: uuid.UUID
    codigo: str
    orcamento_id: uuid.UUID
    cliente: PessoaResumo
    vendedor: PessoaResumo
    versao: int
    valor: float
    pago: float
    fechada_em: datetime
    condicao: str
    proxima: ParcelaSaida | None
    situacao: Literal["aguardando_entrada", "em_dia", "atrasada", "quitada"]
    indicacao: float
    indicacao_pct: float
    indicador: str | None
    indicacao_situacao: Literal["sem", "espera_entrada", "liberada", "paga"]
    indicacao_paga_em: date | None


class ResumoPagamentos(BaseModel):
    """Indicadores do topo de Pagamentos (mês corrente no horário de Brasília)."""

    a_receber_mes: float
    a_receber_mes_qtd: int
    recebido_mes: float
    atrasado: float
    atrasado_qtd: int
    entradas_aguardando: int
