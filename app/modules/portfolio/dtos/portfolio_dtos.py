"""Contratos do portfólio do site: projeto no app interno e o que o site público lê."""

import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from app.modules.montagens.dtos.montagem_dtos import MontagemConcluida
from app.modules.portfolio.models import AMBIENTES_PORTFOLIO, ESTILOS_PORTFOLIO

Titulo = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=80)]
Descricao = Annotated[str, StringConstraints(strip_whitespace=True, max_length=600)]


class DadosProjeto(BaseModel):
    """Título, ambiente, estilo, descrição e fotos escolhidas (a primeira é a capa)."""

    model_config = ConfigDict(extra="forbid")

    titulo: Titulo
    ambiente: str
    estilo: str
    descricao: Descricao | None = None
    fotos: list[uuid.UUID] = Field(default_factory=list, max_length=20)

    @field_validator("ambiente")
    @classmethod
    def _ambiente(cls, valor: str) -> str:
        """Aceita só os ambientes da galeria do site."""
        if valor not in AMBIENTES_PORTFOLIO:
            raise ValueError("ambiente desconhecido")
        return valor

    @field_validator("estilo")
    @classmethod
    def _estilo(cls, valor: str) -> str:
        """Aceita só os estilos do site."""
        if valor not in ESTILOS_PORTFOLIO:
            raise ValueError("estilo desconhecido")
        return valor

    @field_validator("fotos")
    @classmethod
    def _sem_repetir(cls, valor: list[uuid.UUID]) -> list[uuid.UUID]:
        """Não deixa a mesma foto duas vezes."""
        if len(set(valor)) != len(valor):
            raise ValueError("foto repetida")
        return valor


class NovoProjeto(DadosProjeto):
    """Projeto novo, feito de uma montagem entregue."""

    montagem_id: uuid.UUID


class ProjetoSaida(BaseModel):
    """Projeto do portfólio no app interno."""

    id: uuid.UUID
    montagem_id: uuid.UUID
    montagem: str
    cliente: str
    titulo: str
    ambiente: str
    estilo: str
    descricao: str | None
    fotos: list[uuid.UUID]
    fotos_da_montagem: list[uuid.UUID]
    publicado: bool
    publicado_em: datetime | None


class OpcoesPortfolio(BaseModel):
    """Ambientes, estilos e montagens entregues para criar projeto."""

    ambientes: list[str]
    estilos: list[str]
    montagens: list[MontagemConcluida]


class ProjetoPublico(BaseModel):
    """Projeto publicado, como o site mostra (sem cliente nem endereço)."""

    id: uuid.UUID
    titulo: str
    ambiente: str
    estilo: str
    descricao: str | None
    fotos: list[uuid.UUID]
    publicado_em: datetime
