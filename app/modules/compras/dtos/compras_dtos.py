"""Contratos de compras: pedidos ao fornecedor e sugestões de compra."""

import enum
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.modules.catalogo.models import Unidade
from app.shared.campos import texto
from app.shared.datas import hoje

Quantidade = Annotated[Decimal, Field(gt=0, le=999_999, max_digits=12, decimal_places=2)]
Custo = Annotated[Decimal, Field(ge=0, le=1_000_000, max_digits=12, decimal_places=4)]


class Situacao(enum.StrEnum):
    """Situação do pedido de compra, calculada pelas notas recebidas e pelas datas."""

    AGUARDANDO = "aguardando"
    ATRASADO = "atrasado"
    PARCIAL = "parcial"
    RECEBIDO = "recebido"
    CANCELADO = "cancelado"


class ItemPedidoEntrada(BaseModel):
    """Produto e quantidade pedidos; custo previsto opcional."""

    model_config = ConfigDict(extra="forbid")

    produto_id: uuid.UUID
    quantidade: Quantidade
    custo_previsto: Custo | None = None


class PedidoCompraCriar(BaseModel):
    """Pedido de compra feito ao fornecedor."""

    model_config = ConfigDict(extra="forbid")

    fornecedor_id: uuid.UUID
    pedido_em: date = Field(default_factory=hoje)
    entrega_prevista: date
    frete: Annotated[Decimal, Field(ge=0, le=1_000_000, decimal_places=2)] = Decimal("0")
    observacoes: texto(500) | None = None
    itens: list[ItemPedidoEntrada] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def _datas(self) -> Self:
        """Pedido não é do futuro e a entrega não vem antes do pedido."""
        if self.pedido_em > hoje():
            raise ValueError("A data do pedido não pode ser futura.")
        if self.entrega_prevista < self.pedido_em:
            raise ValueError("A entrega prevista não pode ser antes do pedido.")
        return self


class NovaEntrega(BaseModel):
    """Mudança da entrega prevista, sempre com motivo."""

    model_config = ConfigDict(extra="forbid")

    entrega_prevista: date
    motivo: texto(300, 3)


class Encerramento(BaseModel):
    """Cancelamento do pedido ou do que falta receber."""

    model_config = ConfigDict(extra="forbid")

    motivo: texto(300, 3)


class ProdutoResumo(BaseModel):
    """Produto do pedido."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    codigo: str
    nome: str
    unidade: Unidade


class FornecedorResumo(BaseModel):
    """Fornecedor do pedido."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    nome_fantasia: str


class ItemPedidoSaida(BaseModel):
    """Item com o que já chegou pelas notas."""

    produto: ProdutoResumo
    quantidade: Decimal
    recebido: Decimal
    custo_previsto: Decimal | None


class PedidoCompraSaida(BaseModel):
    """Pedido de compra com a situação calculada."""

    id: uuid.UUID
    codigo: str
    fornecedor: FornecedorResumo
    pedido_em: date
    entrega_prevista: date
    frete: Decimal
    observacoes: str | None
    situacao: Situacao
    recebido_em: datetime | None
    encerrado_em: datetime | None
    motivo_encerramento: str | None
    quantidade_total: Decimal
    itens: list[ItemPedidoSaida]


class ItemSugestao(BaseModel):
    """Produto que precisa de compra: livre, mínimo, o que está a caminho e o sugerido."""

    produto: ProdutoResumo
    categoria: str
    tem_foto: bool
    saldo: Decimal
    reservado: Decimal
    livre: Decimal
    estoque_minimo: Decimal
    a_caminho: Decimal
    pedidos_a_caminho: list[str]
    sugerido: Decimal
    custo_medio: Decimal
    estimado: Decimal


class GrupoSugestao(BaseModel):
    """Sugestões de um fornecedor, para virar um pedido de compra de cada vez."""

    fornecedor: FornecedorResumo | None
    prazo_entrega_dias: int | None
    pagamento: str | None
    pedido_minimo: Decimal | None
    total_estimado: Decimal
    falta_para_minimo: Decimal
    itens: list[ItemSugestao]


class ResumoCompras(BaseModel):
    """Números do topo da tela de Pedidos de compra."""

    a_caminho: int
    fornecedores_a_caminho: list[str]
    proxima_entrega: date | None
    proxima_entrega_pedido: str | None
    atrasados: int
    recebidos_no_mes: int


class ComprasDoFornecedor(BaseModel):
    """Quanto se comprou do fornecedor no ano, a última nota e os pedidos em aberto."""

    fornecedor_id: uuid.UUID
    comprado_no_ano: Decimal
    ultima_compra: date | None
    ultima_nota: int | None
    pedidos_abertos: int
