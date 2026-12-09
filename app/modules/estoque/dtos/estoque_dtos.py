"""Contratos do estoque: ajustes, movimentos e notas de compra."""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Self

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

from app.modules.catalogo.models import Unidade
from app.modules.estoque.models import TipoMovimento
from app.shared.campos import texto
from app.shared.datas import hoje
from app.shared.documentos import so_digitos

Quantidade = Annotated[Decimal, Field(gt=0, le=999_999, max_digits=12, decimal_places=2)]
Custo = Annotated[Decimal, Field(ge=0, le=1_000_000, max_digits=12, decimal_places=4)]
Valor = Annotated[Decimal, Field(ge=0, le=10_000_000, max_digits=12, decimal_places=2)]


def _chave(valor: str) -> str:
    """Chave de acesso da NF-e: 44 dígitos, aceitando espaços."""
    digitos = so_digitos(valor)
    if len(digitos) != 44:
        raise ValueError("A chave de acesso tem 44 dígitos.")
    return digitos


def _serie(valor: str) -> str:
    """Série da nota: até 3 dígitos, sem zeros à esquerda."""
    if not valor.isdigit() or len(valor) > 3:
        raise ValueError("Série inválida.")
    return str(int(valor))


class AjusteEntrada(BaseModel):
    """Ajuste de inventário: soma ou tira do saldo, sempre com motivo."""

    model_config = ConfigDict(extra="forbid")

    produto_id: uuid.UUID
    quantidade: Annotated[Decimal, Field(ge=-999_999, le=999_999, decimal_places=2)]
    motivo: texto(300, 3)

    @model_validator(mode="after")
    def _nao_zerado(self) -> Self:
        """Ajuste precisa mudar o saldo."""
        if self.quantidade == 0:
            raise ValueError("Informe a quantidade.")
        return self


class ProdutoResumo(BaseModel):
    """Produto com o que a linha do estoque mostra."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    codigo: str
    nome: str
    unidade: Unidade


class PessoaResumo(BaseModel):
    """Quem lançou o movimento ou a nota."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    nome: str


class MovimentoSaida(BaseModel):
    """Linha do histórico de estoque."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    produto: ProdutoResumo
    tipo: TipoMovimento
    quantidade: Decimal
    saldo_depois: Decimal
    nota_id: uuid.UUID | None
    referencia: str | None
    autor: PessoaResumo | None
    criado_em: datetime


class ItemNotaEntrada(BaseModel):
    """Produto da nota com quantidade e custo unitário da nota."""

    model_config = ConfigDict(extra="forbid")

    produto_id: uuid.UUID
    quantidade: Quantidade
    custo_unitario: Custo


class NotaCriar(BaseModel):
    """Lançamento de nota fiscal de compra; o frete é rateado pelos itens."""

    model_config = ConfigDict(extra="forbid")

    fornecedor_id: uuid.UUID
    numero: int = Field(ge=1, le=999_999_999)
    serie: Annotated[str, AfterValidator(_serie)] = "1"
    chave: Annotated[str, AfterValidator(_chave)] | None = None
    emissao: date
    frete: Valor = Decimal("0")
    pedido_compra_id: uuid.UUID | None = None
    observacoes: texto(500) | None = None
    itens: list[ItemNotaEntrada] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def _emissao_passada(self) -> Self:
        """Nota não pode ter emissão no futuro."""
        if self.emissao > hoje():
            raise ValueError("A data de emissão não pode ser futura.")
        return self


class EstornoEntrada(BaseModel):
    """Motivo do estorno da nota."""

    model_config = ConfigDict(extra="forbid")

    motivo: texto(300, 3)


class FornecedorResumo(BaseModel):
    """Fornecedor da nota."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    nome_fantasia: str
    cnpj: str


class ItemNotaSaida(BaseModel):
    """Item da nota com o custo efetivo usado no custo médio."""

    model_config = ConfigDict(from_attributes=True)

    produto: ProdutoResumo
    quantidade: Decimal
    custo_unitario: Decimal
    frete_rateado: Decimal
    custo_efetivo: Decimal


class NotaSaida(BaseModel):
    """Nota de compra lançada."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    fornecedor: FornecedorResumo
    numero: int
    serie: str
    chave: str | None
    emissao: date
    frete: Decimal
    total_produtos: Decimal
    total: Decimal
    pedido_compra_id: uuid.UUID | None
    observacoes: str | None
    estornada_em: datetime | None
    motivo_estorno: str | None
    autor: PessoaResumo | None
    criado_em: datetime
    itens: list[ItemNotaSaida]


class FornecedorDoProduto(BaseModel):
    """Quem vende o produto, com o custo da última nota e quantas notas já vieram."""

    fornecedor_id: uuid.UUID
    nome_fantasia: str
    cnpj: str
    codigo: str | None
    ultimo_custo: Decimal | None
    ultima_compra: date | None
    notas: int
    menor_custo: bool


class ResumoEstoque(BaseModel):
    """Números do topo da tela de Estoque."""

    produtos_com_saldo: int
    abaixo_do_minimo: int
    com_reserva: int
    valor_em_estoque: Decimal


class RetalhoSaida(BaseModel):
    """Retalho do estoque com a ordem que o reservou."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    codigo: str
    material: str
    espessura: Decimal
    textura_id: str
    largura: int
    altura: int
    origem: str
    local: str
    situacao: str
    ordem_id: uuid.UUID | None
    criado_em: datetime
