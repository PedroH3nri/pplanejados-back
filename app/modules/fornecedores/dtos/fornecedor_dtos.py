"""Contratos do cadastro de fornecedores e dos produtos vinculados."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints, model_validator

from app.modules.catalogo.dtos.catalogo_dtos import CategoriaResumo
from app.modules.catalogo.models import Unidade
from app.shared.campos import Cnpj, Telefone, texto

Dias = Annotated[int, Field(ge=0, le=365)]
Valor = Annotated[Decimal, Field(ge=0, le=10_000_000, max_digits=12, decimal_places=2)]
ChaveCategoria = Annotated[str, StringConstraints(pattern=r"^[a-z0-9_]{1,40}$")]
Categorias = Annotated[list[ChaveCategoria], Field(max_length=30)]


class FornecedorCriar(BaseModel):
    """Cadastro de fornecedor; o CNPJ é validado e não pode repetir."""

    model_config = ConfigDict(extra="forbid")

    razao_social: texto(150, 2)
    nome_fantasia: texto(100, 2)
    cnpj: Cnpj
    categorias: Categorias = []
    servico: bool = False
    inscricao_estadual: texto(20) | None = None
    contato: texto(100) | None = None
    telefone: Telefone | None = None
    email: EmailStr | None = None
    endereco: texto(250) | None = None
    prazo_entrega_dias: Dias | None = None
    pagamento: texto(80) | None = None
    pedido_minimo: Valor | None = None
    observacoes: texto(1000) | None = None

    @model_validator(mode="after")
    def _o_que_fornece(self) -> Self:
        """Quem vende produtos diz de quais categorias; serviço sob medida dispensa."""
        if not self.servico and not self.categorias:
            raise ValueError("Escolha pelo menos uma categoria que o fornecedor vende.")
        return self


class FornecedorRapido(BaseModel):
    """Cadastro rápido dentro do pedido ou da nota; o resto se completa depois."""

    model_config = ConfigDict(extra="forbid")

    cnpj: Cnpj
    nome_fantasia: texto(100, 2)
    razao_social: texto(150, 2) | None = None
    contato: texto(100) | None = None
    telefone: Telefone | None = None


class FornecedorAtualizar(BaseModel):
    """Alteração parcial; campos opcionais enviados como nulo são apagados."""

    model_config = ConfigDict(extra="forbid")

    razao_social: texto(150, 2) | None = None
    nome_fantasia: texto(100, 2) | None = None
    cnpj: Cnpj | None = None
    categorias: Categorias | None = None
    servico: bool | None = None
    inscricao_estadual: texto(20) | None = None
    contato: texto(100) | None = None
    telefone: Telefone | None = None
    email: EmailStr | None = None
    endereco: texto(250) | None = None
    prazo_entrega_dias: Dias | None = None
    pagamento: texto(80) | None = None
    pedido_minimo: Valor | None = None
    observacoes: texto(1000) | None = None
    ativo: bool | None = None


class VinculoEntrada(BaseModel):
    """Produto que o fornecedor vende, com o código dele."""

    model_config = ConfigDict(extra="forbid")

    produto_id: uuid.UUID
    codigo: texto(40) | None = None


class ProdutoResumo(BaseModel):
    """Produto vinculado, só com o que a ficha do fornecedor mostra."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    nome: str
    categoria: CategoriaResumo
    unidade: Unidade
    codigo: str
    custo_medio: Decimal


class VinculoSaida(BaseModel):
    """Produto vinculado ao fornecedor."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    codigo: str | None
    produto: ProdutoResumo


class FornecedorSaida(BaseModel):
    """Fornecedor como aparece na lista e na ficha."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    razao_social: str
    nome_fantasia: str
    cnpj: str
    inscricao_estadual: str | None
    contato: str | None
    telefone: str | None
    email: str | None
    endereco: str | None
    prazo_entrega_dias: int | None
    pagamento: str | None
    pedido_minimo: Decimal | None
    observacoes: str | None
    ativo: bool
    criado_em: datetime
    produtos: list[VinculoSaida]
    categorias: list[str]
    servico: bool
    cadastro_incompleto: bool
