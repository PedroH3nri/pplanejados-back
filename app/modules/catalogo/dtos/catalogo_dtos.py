"""Contratos de categorias e produtos do inventário."""

import uuid
from decimal import Decimal
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.modules.catalogo.dtos.fiscal_dtos import Fiscal, FiscalAtualizar
from app.modules.catalogo.models import Unidade
from app.shared.campos import texto

Nome = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]
NomeCategoria = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=2, max_length=60)
]
PADRAO_CODIGO = r"^[A-Za-z0-9._/-]+$"
Codigo = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, to_upper=True, min_length=2, max_length=30, pattern=PADRAO_CODIGO
    ),
]
Perda = Annotated[Decimal, Field(ge=0, le=50, max_digits=5, decimal_places=2)]
Margem = Annotated[Decimal, Field(gt=0, lt=90, max_digits=5, decimal_places=2)]
Quantidade = Annotated[Decimal, Field(ge=0, le=1_000_000, max_digits=12, decimal_places=2)]
Milimetros = Annotated[int, Field(ge=100, le=6000)]
MaterialChapa = Literal["mdf", "mdp", "compensado", "hdf", "flexivel"]
Textura = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9-]{0,39}$")]
Espessura = Annotated[Decimal, Field(gt=0, le=100, max_digits=5, decimal_places=1)]


class CategoriaCriar(Fiscal):
    """Cadastro de categoria: padrão de unidade, perda, margem e fiscal dos produtos dela."""

    model_config = ConfigDict(extra="forbid")

    nome: NomeCategoria
    descricao: texto(160) | None = None
    unidade: Unidade = Unidade.UNIDADE
    perda_percentual: Perda = Decimal("0")
    margem_padrao: Margem | None = None


class CategoriaAtualizar(FiscalAtualizar):
    """Alteração parcial; margem vazia volta a usar a dos cadastros do montador."""

    model_config = ConfigDict(extra="forbid")

    nome: NomeCategoria | None = None
    descricao: texto(160) | None = None
    unidade: Unidade | None = None
    perda_percentual: Perda | None = None
    margem_padrao: Margem | None = None
    ativo: bool | None = None


class CategoriaResumo(BaseModel):
    """Categoria como aparece dentro do produto."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    chave: str
    nome: str


class CategoriaSaida(CategoriaResumo):
    """Categoria com o padrão, quantos produtos herdam e o valor em estoque."""

    descricao: str | None
    unidade: Unidade
    perda_percentual: Decimal
    margem_padrao: Decimal | None
    ncm: str | None
    cest: str | None
    origem: str
    unidade_tributavel: str | None
    cfop: str
    icms_cst: str | None
    icms_aliquota: Decimal
    ipi_cst: str
    ipi_aliquota: Decimal
    tem_fiscal: bool
    ativo: bool
    produtos: int = 0
    com_fiscal_proprio: int = 0
    abaixo_minimo: int = 0
    valor_estoque: Decimal = Decimal("0")


class CategoriaSalva(CategoriaSaida):
    """Resposta ao salvar: quantos produtos mudaram e quantos mantiveram campo próprio."""

    atualizados: int = 0
    mantidos: int = 0


class _MedidasDaChapa(BaseModel):
    """Chapa guarda o próprio tamanho; o plano de corte usa essa medida."""

    unidade: Unidade | None = None
    chapa_largura: Milimetros | None = None
    chapa_altura: Milimetros | None = None

    @model_validator(mode="after")
    def _chapa_com_tamanho(self) -> Self:
        """Produto vendido por chapa precisa de largura e altura."""
        if self.unidade == Unidade.CHAPA and not (self.chapa_largura and self.chapa_altura):
            raise ValueError("Chapa precisa da largura e da altura em mm.")
        return self


class ProdutoCriar(_MedidasDaChapa, Fiscal):
    """Cadastro de produto; saldo e custo vêm só das notas e movimentos do estoque."""

    model_config = ConfigDict(extra="forbid")

    codigo: Codigo
    nome: Nome
    categoria_id: uuid.UUID
    unidade: Unidade = Unidade.UNIDADE
    compra_por: texto(60) | None = None
    espessura: Espessura | None = None
    uso_montador: texto(80) | None = None
    material_chapa: MaterialChapa | None = None
    textura_id: Textura | None = None
    perda_percentual: Perda | None = None
    estoque_minimo: Quantidade = Decimal("0")


class ProdutoAtualizar(_MedidasDaChapa, FiscalAtualizar):
    """Alteração parcial do produto (saldo e custo só mudam pelo estoque)."""

    model_config = ConfigDict(extra="forbid")

    codigo: Codigo | None = None
    nome: Nome | None = None
    categoria_id: uuid.UUID | None = None
    compra_por: texto(60) | None = None
    espessura: Espessura | None = None
    uso_montador: texto(80) | None = None
    material_chapa: MaterialChapa | None = None
    textura_id: Textura | None = None
    perda_percentual: Perda | None = None
    estoque_minimo: Quantidade | None = None
    ativo: bool | None = None


class ProdutoRapido(BaseModel):
    """Cadastro rápido dentro do pedido ou da nota: o resto vem da categoria."""

    model_config = ConfigDict(extra="forbid")

    codigo: Codigo
    nome: Nome
    categoria_id: uuid.UUID


class ProdutoSaida(BaseModel):
    """Produto com saldo, livre, custo médio e o fiscal calculado para o regime atual."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    codigo: str
    nome: str
    categoria_id: uuid.UUID
    categoria: CategoriaResumo
    unidade: Unidade
    compra_por: str | None
    chapa_largura: int | None
    chapa_altura: int | None
    espessura: Decimal | None
    uso_montador: str | None
    material_chapa: str | None
    textura_id: str | None
    perda_percentual: Decimal
    estoque_minimo: Decimal
    saldo: Decimal
    reservado: Decimal
    livre: Decimal
    abaixo_minimo: bool
    custo_medio: Decimal
    valor_estoque: Decimal
    tem_foto: bool
    ncm: str | None
    cest: str | None
    origem: str
    unidade_tributavel: str
    cfop: str
    icms_cst: str | None
    icms_aliquota: Decimal
    ipi_cst: str
    ipi_aliquota: Decimal
    pis_aliquota: Decimal | None
    cofins_aliquota: Decimal | None
    fiscal_completo: bool
    campos_proprios: list[str]
    cadastro_incompleto: bool
    ativo: bool
