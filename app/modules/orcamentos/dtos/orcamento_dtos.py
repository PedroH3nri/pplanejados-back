"""Contratos de entrada e saída do orçamento (rascunho por cômodos)."""

import uuid
from datetime import datetime
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.modules.clientes.dtos.cliente_dtos import PessoaResumo
from app.modules.montador.dtos.planta import Planta
from app.modules.orcamentos.models import SituacaoOrcamento
from app.modules.orcamentos.services.opcoes import PARTES, TIPOS_COMODO, material_valido
from app.shared.campos import texto

Milimetros = Annotated[int, Field(ge=1, le=100_000)]
TipoComodo = Literal[TIPOS_COMODO]
Parte = Literal[PARTES]


class OrcamentoCriar(BaseModel):
    """Novo orçamento: sempre para um endereço do cliente."""

    model_config = ConfigDict(extra="forbid")

    cliente_id: uuid.UUID
    endereco_id: uuid.UUID
    visita_id: uuid.UUID | None = None


class MedidaEntrada(BaseModel):
    """Medida tirada na obra, em milímetros."""

    model_config = ConfigDict(extra="forbid")

    onde: texto(80, 0) = ""
    largura: Milimetros | None = None
    altura: Milimetros | None = None
    profundidade: Milimetros | None = None


class ComodoAtualizar(BaseModel):
    """Campos do cômodo que mudaram; medidas vêm sempre completas (substituem as anteriores)."""

    model_config = ConfigDict(extra="forbid")

    tipo: TipoComodo | None = None
    identificacao: texto(60, 0) | None = None
    pedido: texto(4000, 0) | None = None
    combinacao: texto(300, 0) | None = None
    materiais: dict[Parte, Annotated[str, Field(max_length=60)] | None] | None = None
    medidas: Annotated[list[MedidaEntrada], Field(max_length=30)] | None = None

    @model_validator(mode="after")
    def _materiais_do_cadastro(self) -> Self:
        """Aceita só materiais que existem nos cadastros da empresa."""
        for parte, valor in (self.materiais or {}).items():
            if not material_valido(parte, valor):
                raise ValueError(f"material desconhecido em {parte}")
        return self


class MedidaSaida(BaseModel):
    """Medida do cômodo em milímetros."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    onde: str
    largura: int | None
    altura: int | None
    profundidade: int | None


class FotoSaida(BaseModel):
    """Foto do cômodo (o arquivo sai por GET /orcamentos/{id}/fotos/{foto_id})."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    criado_em: datetime


class ComodoSaida(BaseModel):
    """Cômodo com nome para exibir, medidas, fotos e materiais por parte."""

    id: uuid.UUID
    ordem: int
    tipo: str | None
    identificacao: str | None
    nome: str
    pedido: str | None
    combinacao: str | None
    materiais: dict[str, str | None]
    medidas: list[MedidaSaida]
    fotos: list[FotoSaida]
    planta: Planta | None = None


class EnderecoResumo(BaseModel):
    """Endereço do orçamento numa linha."""

    id: uuid.UUID
    apelido: str | None
    linha: str
    bairro: str


class VisitaDoOrcamento(BaseModel):
    """Visita em que o orçamento foi aberto (pelo botão da visita ou pelo horário)."""

    id: uuid.UUID
    descricao: str


class OrcamentoDetalhe(BaseModel):
    """Orçamento com cliente, endereço, vendedor e cômodos."""

    id: uuid.UUID
    codigo: str
    situacao: SituacaoOrcamento
    versao: int
    cliente: PessoaResumo
    endereco: EnderecoResumo
    vendedor: PessoaResumo
    comodos: list[ComodoSaida]
    visita: VisitaDoOrcamento | None = None
    criado_em: datetime
    atualizado_em: datetime


class OrcamentoResumo(BaseModel):
    """Linha da lista de orçamentos."""

    id: uuid.UUID
    codigo: str
    situacao: SituacaoOrcamento
    cliente: PessoaResumo
    endereco: EnderecoResumo
    vendedor: PessoaResumo
    comodos: list[str]
    versao: int
    total: float
    aprovacao_pedida: bool
    atualizado_em: datetime


class OpcaoMaterial(BaseModel):
    """Opção de material com a cor da amostra, quando houver."""

    valor: str
    rotulo: str
    cor: str | None


class OpcoesOrcamento(BaseModel):
    """Tipos de cômodo e materiais por parte, para os selects da tela."""

    tipos_comodo: list[str]
    materiais: dict[str, list[OpcaoMaterial]]
